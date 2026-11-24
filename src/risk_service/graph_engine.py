"""In-Memory Sliding-Window Temporal Multigraph Engine (CHAKRA-DPI Layer 3).

Implements:
1. G_t = (V, E_t): NetworkX MultiDiGraph tracking pseudonymous cross-bank transaction flows.
2. Sliding-window management: advance_window(t), O(k) min-heap edge eviction.
3. Statutory threshold filtering: enforces RBI minimum transaction threshold (INR >= 1,000).
4. Mathematical features per PRD Section 5.1:
   - Pass-Through Velocity V_p(u, Delta T) with exponential half-life decay.
   - Recipient Distribution Entropy H_out(u, Delta T) and Fan-In Entropy H_in(u, Delta T).
   - 2-hop structural aggregation (upstream/downstream distinct tokens & volumes).
5. Linked-token ego subgraph extraction with node capping for War-Room UI inspection.
6. DB replay and high-throughput streaming ingestion.

Algorithmic Time & Space Complexity:
-------------------------------------
- Edge Ingestion: O(log K) per edge (O(1) graph insertion + O(log K) min-heap push, where K is active window edges).
- Sliding Window Eviction: O(M log K) where M is the number of expired edges evicted at time t.
- Node Feature Computation: O(deg(u) + sum_{v in N(u)} deg(v)), strictly linear in the 2-hop neighborhood size.
- Ego Subgraph Extraction: O(|V_sub| + |E_sub|) via bounded breadth-first search capped at max_nodes.
- Space Complexity: O(|V| + |E_t|) where E_t is the set of edges active within the rolling window (typically 24h).
"""

from __future__ import annotations

import datetime
import heapq
import math
import os
import sqlite3
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import networkx as nx
import yaml


@dataclass(frozen=True)
class GraphEdge:
    """Immutable representation of a pseudonymous directed multigraph edge."""
    edge_id: str
    src_token: str
    dst_token: str
    log_amount: float
    amount_inr: float
    delta_t_sec: float
    channel_id: str
    source_bank_id: str
    epoch_id: str
    event_ts: str
    event_unix: float


@dataclass
class NodeFeatures:
    """Derived structural and velocity feature payload for a pseudonymous token."""
    token: str
    v_p: float
    h_out: float
    h_in: float
    in_degree: int
    out_degree: int
    in_volume_inr: float
    out_volume_inr: float
    log_in_volume: float
    log_out_volume: float
    mean_holding_time_sec: float
    distinct_upstream_2hop: int
    distinct_downstream_2hop: int
    inbound_volume_2hop_inr: float
    outbound_volume_2hop_inr: float
    feature_version: str
    as_of_ts: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert features to JSON-serializable dictionary."""
        return asdict(self)


class TemporalGraphEngine:
    """In-memory sliding-window directed multigraph engine for streaming fraud velocity detection."""

    def __init__(
        self,
        config_path: str = "configs/features_v1.yaml",
        rolling_window_sec: Optional[int] = None,
        velocity_decay_lambda: Optional[float] = None,
        rbi_threshold_inr: Optional[float] = None,
        epsilon: float = 1.0,
        feature_version: str = "features_v1",
        window_seconds: Optional[int] = None,
        decay_lambda: Optional[float] = None,
    ):
        if window_seconds is not None and rolling_window_sec is None:
            rolling_window_sec = window_seconds
        if decay_lambda is not None and velocity_decay_lambda is None:
            velocity_decay_lambda = decay_lambda

        self.config_path = config_path
        self.feature_version = feature_version
        self.epsilon = epsilon

        # Load defaults from config file if available
        cfg: Dict[str, Any] = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}

        tw = cfg.get("temporal_windows", {})
        stat = cfg.get("statutory", {})

        self.rolling_window_sec = rolling_window_sec or int(tw.get("rolling_window_sec", 3600))
        self.velocity_decay_lambda = velocity_decay_lambda or float(tw.get("velocity_decay_lambda", 0.00385))
        self.rbi_threshold_inr = rbi_threshold_inr or float(stat.get("rbi_threshold_inr", 1000.0))

        # Core Graph Data Structures
        self.graph = nx.MultiDiGraph()

        # Sliding window state
        self.current_window_end: float = 0.0
        self.current_window_start: float = 0.0

        # Min-heap for O(k) eviction: elements are (event_unix, counter, edge_id, src_token, dst_token, key)
        self._expiry_heap: List[Tuple[float, int, str, str, str, int]] = []
        self._edge_counter: int = 0
        self._ingested_edge_ids: Set[str] = set()

    @property
    def node_count(self) -> int:
        """Return active node count in current window."""
        return self.graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        """Return active edge count in current window."""
        return self.graph.number_of_edges()

    def parse_timestamp(self, ts_input: Union[str, float, datetime.datetime]) -> Tuple[str, float]:
        """Convert ISO-8601 string, UNIX timestamp, or datetime into canonical (ISO_str, unix_float)."""
        if isinstance(ts_input, (int, float)):
            dt = datetime.datetime.fromtimestamp(float(ts_input), tz=datetime.timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), float(ts_input)
        elif isinstance(ts_input, datetime.datetime):
            dt = ts_input if ts_input.tzinfo else ts_input.replace(tzinfo=datetime.timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), dt.timestamp()
        elif isinstance(ts_input, str):
            clean_ts = ts_input.strip()
            dt = datetime.datetime.fromisoformat(clean_ts.replace("Z", "+00:00"))
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), dt.timestamp()
        else:
            raise ValueError(f"Unsupported timestamp format: {ts_input}")

    def ingest(self, edge: Union[GraphEdge, Dict[str, Any]]) -> bool:
        """Ingest a pseudonymous transaction edge into the active sliding multigraph.

        Enforces:
        - Input validation: rejects missing accounts, empty tokens, non-numeric or NaN amounts.
        - Statutory threshold filter: amount >= rbi_threshold_inr (INR 1,000).
        - Idempotency: duplicate edge_ids are ignored.
        - Temporal ordering: edges older than the current sliding window cutoff are rejected.
        - Automatic window advancement if event_ts > current_window_end.

        Returns:
            True if edge was ingested, False if filtered out, invalid, or duplicate.
        """
        if isinstance(edge, GraphEdge):
            edge_id = str(edge.edge_id)
            src = str(edge.src_token).strip()
            dst = str(edge.dst_token).strip()
            log_amt = float(edge.log_amount)
            amt_inr = float(edge.amount_inr)
            delta_t = float(edge.delta_t_sec)
            channel = str(edge.channel_id)
            bank_id = str(edge.source_bank_id)
            epoch_id = str(edge.epoch_id)
            event_ts, event_unix = str(edge.event_ts), float(edge.event_unix)
        elif isinstance(edge, dict):
            # Validate required dictionary keys
            if not all(k in edge for k in ("edge_id", "src_token", "dst_token", "event_ts")):
                return False

            edge_id = str(edge["edge_id"]).strip()
            src = str(edge["src_token"]).strip()
            dst = str(edge["dst_token"]).strip()

            # Reject empty account references or self-loops
            if not edge_id or not src or not dst or src == dst:
                return False

            # Compute / reconcile amount_inr and log_amount safely
            try:
                if "log_amount" in edge and "amount_inr" not in edge:
                    log_amt = float(edge["log_amount"])
                    amt_inr = round(max(0.0, math.exp(log_amt) - 1.0), 2)
                elif "amount_inr" in edge and "log_amount" not in edge:
                    amt_inr = float(edge["amount_inr"])
                    log_amt = round(math.log(1.0 + max(0.0, amt_inr)), 4)
                else:
                    log_amt = float(edge.get("log_amount", 0.0))
                    amt_inr = float(edge.get("amount_inr", 0.0))
            except (ValueError, TypeError, OverflowError):
                return False

            try:
                delta_t = float(edge.get("delta_t_sec", 0.0))
            except (ValueError, TypeError):
                delta_t = 0.0

            channel = str(edge.get("channel_id", "UPI"))
            bank_id = str(edge.get("source_bank_id", "UNKNOWN"))
            epoch_id = str(edge.get("epoch_id", "EPOCH-DEFAULT"))

            try:
                event_ts, event_unix = self.parse_timestamp(edge["event_ts"])
            except (ValueError, TypeError):
                return False
        else:
            return False

        # Reject NaN, Inf, or negative amounts
        if math.isnan(amt_inr) or math.isinf(amt_inr) or math.isnan(log_amt) or math.isinf(log_amt):
            return False

        # 1. Statutory Threshold Filter (ADR-010)
        # Transactions under the statutory threshold (default: INR 1,000) are excluded from the central graph
        if amt_inr < (self.rbi_threshold_inr - 0.01):
            return False

        # 2. Idempotency Check
        if edge_id in self._ingested_edge_ids:
            return False

        # 3. Initialize window if this is the first edge
        if self.current_window_end == 0.0:
            self.current_window_end = event_unix
            self.current_window_start = event_unix - self.rolling_window_sec

        # 4. Discard edges older than current sliding window cutoff
        if event_unix < self.current_window_start:
            return False

        # 5. Insert edge into NetworkX MultiDiGraph
        key = self.graph.add_edge(
            src,
            dst,
            edge_id=edge_id,
            log_amount=log_amt,
            amount_inr=amt_inr,
            delta_t_sec=delta_t,
            channel_id=channel,
            source_bank_id=bank_id,
            epoch_id=epoch_id,
            event_ts=event_ts,
            event_unix=event_unix
        )

        # 6. Record in eviction min-heap
        self._edge_counter += 1
        heapq.heappush(
            self._expiry_heap,
            (event_unix, self._edge_counter, edge_id, src, dst, key)
        )
        self._ingested_edge_ids.add(edge_id)

        # 7. Advance window if event moves forward in time
        if event_unix > self.current_window_end:
            self.advance_window(event_unix)

        return True

    def advance_window(self, current_time: Union[str, float, datetime.datetime]) -> int:
        """Advance the sliding window to current_time and evict all expired edges."""
        _, current_unix = self.parse_timestamp(current_time)
        self.current_window_end = max(self.current_window_end, current_unix)
        self.current_window_start = self.current_window_end - self.rolling_window_sec
        return self.evict_old_edges(self.current_window_start)

    def evict_old_edges(self, cutoff_unix: float) -> int:
        """Evict edges with event_unix < cutoff_unix from the multigraph in O(k log N) time."""
        evicted_count = 0
        while self._expiry_heap and self._expiry_heap[0][0] < cutoff_unix:
            t_event, _, edge_id, src, dst, key = heapq.heappop(self._expiry_heap)
            if self.graph.has_edge(src, dst, key=key):
                self.graph.remove_edge(src, dst, key=key)
                evicted_count += 1

                # Clean up isolated nodes
                if self.graph.has_node(src) and self.graph.degree(src) == 0:
                    self.graph.remove_node(src)
                if self.graph.has_node(dst) and self.graph.degree(dst) == 0:
                    self.graph.remove_node(dst)

            self._ingested_edge_ids.discard(edge_id)

        return evicted_count

    def compute_node_features(
        self,
        token: str,
        as_of_ts: Optional[Union[str, float, datetime.datetime]] = None
    ) -> NodeFeatures:
        """Compute PRD 5.1 mathematical features for a given target token.

        Features computed:
        - V_p: Pass-Through Velocity with exponential decay exp(-lambda * tau_hold).
        - H_out: Recipient Distribution Entropy (fan-out dispersion).
        - H_in: Source Distribution Entropy (fan-in aggregation).
        - Degree & volumes: in/out degree, raw volume, log volume.
        - 2-hop structural aggregation: distinct upstream/downstream tokens, 2-hop volume.
        """
        ref_iso, ref_unix = self.parse_timestamp(as_of_ts or self.current_window_end or time.time())
        cutoff_unix = ref_unix - self.rolling_window_sec

        # Zero-state fallback if node is absent from active multigraph
        if not self.graph.has_node(token):
            return NodeFeatures(
                token=token,
                v_p=0.0,
                h_out=0.0,
                h_in=0.0,
                in_degree=0,
                out_degree=0,
                in_volume_inr=0.0,
                out_volume_inr=0.0,
                log_in_volume=0.0,
                log_out_volume=0.0,
                mean_holding_time_sec=0.0,
                distinct_upstream_2hop=0,
                distinct_downstream_2hop=0,
                inbound_volume_2hop_inr=0.0,
                outbound_volume_2hop_inr=0.0,
                feature_version=self.feature_version,
                as_of_ts=ref_iso
            )

        # 1. 1-Hop In/Out Edges Extraction (guarded against future edge leakage if as_of_ts provided)
        if as_of_ts is not None:
            in_edges = [
                e for e in self.graph.in_edges(token, data=True, keys=True)
                if cutoff_unix <= float(e[3].get("event_unix", ref_unix)) <= ref_unix
            ]
            out_edges = [
                e for e in self.graph.out_edges(token, data=True, keys=True)
                if cutoff_unix <= float(e[3].get("event_unix", ref_unix)) <= ref_unix
            ]
        else:
            in_edges = list(self.graph.in_edges(token, data=True, keys=True))
            out_edges = list(self.graph.out_edges(token, data=True, keys=True))

        in_degree = len(in_edges)
        out_degree = len(out_edges)

        # 2. Volumes: log_amount weights and raw INR sums
        w_in = sum(float(e[3].get("log_amount", 0.0)) for e in in_edges)
        w_out = sum(float(e[3].get("log_amount", 0.0)) for e in out_edges)

        raw_in_vol = sum(float(e[3].get("amount_inr", 0.0)) for e in in_edges)
        raw_out_vol = sum(float(e[3].get("amount_inr", 0.0)) for e in out_edges)

        # 3. Mean Holding Time tau_hold(u)
        if out_degree > 0:
            mean_hold = sum(float(e[3].get("delta_t_sec", 0.0)) for e in out_edges) / out_degree
        else:
            mean_hold = 86400.0  # Mature balance holding time default

        # 4. Pass-Through Velocity V_p (PRD Section 5.1, Eq 1)
        # V_p = [ min(W_in, W_out) / (W_in + eps) ] * exp(-lambda * tau_hold)
        if w_in > 0.0 and w_out > 0.0:
            flow_ratio = min(w_in, w_out) / (w_in + self.epsilon)
            decay_factor = math.exp(-self.velocity_decay_lambda * max(0.0, mean_hold))
            v_p = round(max(0.0, min(1.0, flow_ratio * decay_factor)), 4)
        else:
            v_p = 0.0

        # 5. Recipient Distribution Entropy H_out (PRD Section 5.1, Eq 2)
        # H_out = - sum(p_uv * log2(p_uv)) where p_uv = Amount(u->v) / TotalOut(u)
        if out_degree > 0 and raw_out_vol > 0.0:
            recipient_amounts: Dict[str, float] = {}
            for e in out_edges:
                dst_node = e[1]
                amt = float(e[3].get("amount_inr", 0.0))
                recipient_amounts[dst_node] = recipient_amounts.get(dst_node, 0.0) + amt

            if len(recipient_amounts) > 1:
                h_out = 0.0
                for amt in recipient_amounts.values():
                    p_uv = amt / raw_out_vol
                    if p_uv > 0.0:
                        h_out -= p_uv * math.log2(p_uv)
                h_out = round(max(0.0, h_out), 4)
            else:
                h_out = 0.0
        else:
            h_out = 0.0

        # 6. Fan-In Distribution Entropy H_in (Analogous inbound dispersion metric)
        if in_degree > 0 and raw_in_vol > 0.0:
            source_amounts: Dict[str, float] = {}
            for e in in_edges:
                src_node = e[0]
                amt = float(e[3].get("amount_inr", 0.0))
                source_amounts[src_node] = source_amounts.get(src_node, 0.0) + amt

            if len(source_amounts) > 1:
                h_in = 0.0
                for amt in source_amounts.values():
                    q_vu = amt / raw_in_vol
                    if q_vu > 0.0:
                        h_in -= q_vu * math.log2(q_vu)
                h_in = round(max(0.0, h_in), 4)
            else:
                h_in = 0.0
        else:
            h_in = 0.0

        # 7. 2-Hop Structural Neighborhood Aggregations
        # Upstream 1-hop & 2-hop
        upstream_1hop: Set[str] = {e[0] for e in in_edges if e[0] != token}
        upstream_2hop: Set[str] = set()
        inbound_vol_2hop = 0.0

        for u1 in upstream_1hop:
            for u2_edge in self.graph.in_edges(u1, data=True):
                evt_u = float(u2_edge[2].get("event_unix", ref_unix))
                if as_of_ts is None or (cutoff_unix <= evt_u <= ref_unix):
                    w = u2_edge[0]
                    if w != token:
                        upstream_2hop.add(w)
                        inbound_vol_2hop += float(u2_edge[2].get("amount_inr", 0.0))

        distinct_upstream_2hop = len(upstream_1hop.union(upstream_2hop))

        # Downstream 1-hop & 2-hop
        downstream_1hop: Set[str] = {e[1] for e in out_edges if e[1] != token}
        downstream_2hop: Set[str] = set()
        outbound_vol_2hop = 0.0

        for d1 in downstream_1hop:
            for d2_edge in self.graph.out_edges(d1, data=True):
                evt_d = float(d2_edge[2].get("event_unix", ref_unix))
                if as_of_ts is None or (cutoff_unix <= evt_d <= ref_unix):
                    w = d2_edge[1]
                    if w != token:
                        downstream_2hop.add(w)
                        outbound_vol_2hop += float(d2_edge[2].get("amount_inr", 0.0))

        distinct_downstream_2hop = len(downstream_1hop.union(downstream_2hop))

        return NodeFeatures(
            token=token,
            v_p=v_p,
            h_out=h_out,
            h_in=h_in,
            in_degree=in_degree,
            out_degree=out_degree,
            in_volume_inr=round(raw_in_vol, 2),
            out_volume_inr=round(raw_out_vol, 2),
            log_in_volume=round(w_in, 4),
            log_out_volume=round(w_out, 4),
            mean_holding_time_sec=round(mean_hold, 2),
            distinct_upstream_2hop=distinct_upstream_2hop,
            distinct_downstream_2hop=distinct_downstream_2hop,
            inbound_volume_2hop_inr=round(inbound_vol_2hop, 2),
            outbound_volume_2hop_inr=round(outbound_vol_2hop, 2),
            feature_version=self.feature_version,
            as_of_ts=ref_iso
        )

    def compute_all_features(
        self,
        as_of_ts: Optional[Union[str, float, datetime.datetime]] = None
    ) -> Dict[str, NodeFeatures]:
        """Compute feature vectors for all active nodes in the multigraph."""
        return {node: self.compute_node_features(node, as_of_ts=as_of_ts) for node in self.graph.nodes()}

    def get_subgraph(
        self,
        target_token: str,
        radius: int = 2,
        max_nodes: int = 50
    ) -> Dict[str, Any]:
        """Extract a linked-token ego subgraph around target_token up to radius hops.

        Used by:
        - Streamlit War-Room Dashboard network visualizer.
        - `advisory_cases.linked_tokens_json` provenance payload.
        """
        if not self.graph.has_node(target_token):
            return {
                "target_token": target_token,
                "nodes": [],
                "edges": [],
                "node_count": 0,
                "edge_count": 0,
                "radius": radius
            }

        # BFS on undirected view to capture both incoming and outgoing counterparties
        undirected_view = self.graph.to_undirected(as_view=True)
        lengths = nx.single_source_shortest_path_length(undirected_view, target_token, cutoff=radius)

        # Prioritize nodes: target first, then 1-hop, then 2-hop sorted by degree
        sorted_nodes = sorted(
            lengths.keys(),
            key=lambda n: (lengths[n], -self.graph.degree(n))
        )[:max_nodes]
        subgraph_nodes_set = set(sorted_nodes)

        # Extract node details
        nodes_data = []
        for n in sorted_nodes:
            in_vol = sum(float(e[2].get("amount_inr", 0.0)) for e in self.graph.in_edges(n, data=True))
            out_vol = sum(float(e[2].get("amount_inr", 0.0)) for e in self.graph.out_edges(n, data=True))
            nodes_data.append({
                "token": n,
                "is_target": (n == target_token),
                "hop_distance": lengths[n],
                "in_degree": self.graph.in_degree(n),
                "out_degree": self.graph.out_degree(n),
                "in_volume_inr": round(in_vol, 2),
                "out_volume_inr": round(out_vol, 2)
            })

        # Extract edges between retained nodes
        edges_data = []
        for u, v, k, data in self.graph.edges(sorted_nodes, data=True, keys=True):
            if v in subgraph_nodes_set:
                edges_data.append({
                    "edge_id": data.get("edge_id", f"{u}_{v}_{k}"),
                    "source": u,
                    "target": v,
                    "amount_inr": data.get("amount_inr", 0.0),
                    "log_amount": data.get("log_amount", 0.0),
                    "delta_t_sec": data.get("delta_t_sec", 0.0),
                    "channel": data.get("channel_id", "UPI"),
                    "source_bank_id": data.get("source_bank_id", ""),
                    "timestamp": data.get("event_ts", "")
                })

        return {
            "target_token": target_token,
            "nodes": nodes_data,
            "edges": edges_data,
            "node_count": len(nodes_data),
            "edge_count": len(edges_data),
            "radius": radius
        }

    def replay_from_db(
        self,
        db_path: str = "data/central/risk_relay.db",
        start_ts: Optional[str] = None,
        end_ts: Optional[str] = None,
        batch_size: int = 5000,
        advance_window: bool = True
    ) -> int:
        """Replay pseudonymous edges from SQLite database in strict chronological order.

        Simulates real-time streaming ingestion into the temporal multigraph.
        """
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"Database not found: {db_path}")

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        query = [
            "SELECT edge_id, src_token, dst_token, log_amount, delta_t_sec, channel_id, source_bank_id, epoch_id, event_ts",
            "FROM pseudonymous_edges",
            "WHERE 1=1"
        ]
        params: List[Any] = []

        if start_ts:
            query.append("AND event_ts >= ?")
            params.append(start_ts)
        if end_ts:
            query.append("AND event_ts <= ?")
            params.append(end_ts)

        query.append("ORDER BY event_ts ASC, edge_id ASC")
        cur.execute(" ".join(query), tuple(params))

        ingested_count = 0
        while True:
            rows = cur.fetchmany(batch_size)
            if not rows:
                break
            for r in rows:
                edge_dict = dict(r)
                if self.ingest(edge_dict):
                    ingested_count += 1

        conn.close()
        return ingested_count

    def benchmark_throughput(self, n_edges: int = 50000) -> Dict[str, Any]:
        """Execute a quick CPU-efficiency throughput benchmark on N synthetic edges."""
        print(f"[*] Benchmarking Temporal Graph Ingestion throughput on {n_edges:,} synthetic edges...")
        t_base = datetime.datetime(2026, 11, 22, 10, 0, 0, tzinfo=datetime.timezone.utc)

        # Generate N synthetic edges across 5,000 nodes
        sample_edges = []
        for i in range(n_edges):
            src_idx = i % 5000
            dst_idx = (i + 1 + (i % 7)) % 5000
            amt = 1000.0 + (i % 15000)
            log_amt = round(math.log(1.0 + amt), 4)
            delta_t = float(30 + (i % 300))
            t_evt = t_base + datetime.timedelta(seconds=int(i * 0.1))

            sample_edges.append(GraphEdge(
                edge_id=f"BENCH_EDGE_{i:07d}",
                src_token=f"TOK_SRC_{src_idx:05d}",
                dst_token=f"TOK_DST_{dst_idx:05d}",
                log_amount=log_amt,
                amount_inr=amt,
                delta_t_sec=delta_t,
                channel_id="UPI",
                source_bank_id="BANK_A",
                epoch_id="EPOCH-BENCH",
                event_ts=t_evt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                event_unix=t_evt.timestamp()
            ))

        # Measure ingestion
        start_wall = time.perf_counter()
        start_cpu = time.process_time()

        accepted = 0
        for e in sample_edges:
            if self.ingest(e):
                accepted += 1

        elapsed_wall = time.perf_counter() - start_wall
        elapsed_cpu = time.process_time() - start_cpu

        throughput_edges_sec = n_edges / elapsed_wall if elapsed_wall > 0 else 0.0

        metrics = {
            "total_edges": n_edges,
            "accepted_edges": accepted,
            "active_nodes_in_window": self.node_count,
            "active_edges_in_window": self.edge_count,
            "wall_time_sec": round(elapsed_wall, 4),
            "cpu_time_sec": round(elapsed_cpu, 4),
            "throughput_edges_per_sec": round(throughput_edges_sec, 1)
        }

        print(f"[✔] Throughput: {throughput_edges_sec:,.1f} edges/sec | Wall: {elapsed_wall:.3f}s | CPU: {elapsed_cpu:.3f}s | Active in Window: {self.edge_count:,} edges, {self.node_count:,} nodes")
        return metrics


if __name__ == "__main__":
    engine = TemporalGraphEngine()
    engine.benchmark_throughput(50000)
