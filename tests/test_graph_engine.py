"""Unit and integration tests for Phase 07: Temporal Graph Engine.

Verifies:
1. Hand-computed Pass-Through Velocity V_p against exact arithmetic.
2. Hand-computed Recipient/Sender Distribution Entropy H_out and H_in.
3. Statutory threshold enforcement (INR 1,000 filter).
4. Sliding window eviction and isolated node pruning.
5. 2-hop upstream/downstream neighborhood aggregations.
6. Edge case handling (zero inflow, single edge, parallel edges, out-of-order timestamps).
7. Linked-token ego subgraph extraction with radius and max_nodes cap.
8. Fraud mule (Konnagar) vs benign accumulator (Durga Puja merchant) velocity contrast.
9. Database replay from risk_relay.db.
"""

import math
import os
import pytest
from datetime import datetime, timezone, timedelta

from src.risk_service.graph_engine import TemporalGraphEngine, GraphEdge


def test_hand_computed_v_p():
    """Verify Pass-Through Velocity V_p matches exact hand arithmetic.

    Arithmetic Specification:
    -------------------------
    Formula: V_p(u, Delta T) = (min(W_in, W_out) / (W_in + epsilon)) * exp(-lambda * tau_hold)
    Parameters:
      epsilon = 1.0
      lambda = 0.00385 (half-life ~ 180 seconds)
      tau_hold = mean holding time in seconds
      w(e) = log(1 + Amount)

    Scenario Setup:
      Node B receives inflow A -> B: Amount = 9,999 INR => w_in = ln(10000) = 9.210340
      Node B sends outflow B -> C: Amount = 9,999 INR => w_out = ln(10000) = 9.210340
      Holding time delta_t = 60.0 seconds
      tau_hold = 60.0

    Step-by-step calculation:
      flow_ratio = min(9.210340, 9.210340) / (9.210340 + 1.0)
                 = 9.210340 / 10.210340
                 = 0.902060
      decay = exp(-0.00385 * 60.0)
            = exp(-0.231)
            = 0.793739
      V_p = 0.902060 * 0.793739 = 0.715998 (~ 0.7160)
    """
    engine = TemporalGraphEngine(window_seconds=3600, decay_lambda=0.00385, epsilon=1.0)
    base_t = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)

    # Inflow A -> B
    e1 = {
        "edge_id": "e_in_1",
        "src_token": "token_A",
        "dst_token": "token_B",
        "amount_inr": 9999.0,
        "delta_t_sec": 300.0,
        "event_ts": base_t.isoformat()
    }
    # Outflow B -> C (holding time = 60.0s)
    e2 = {
        "edge_id": "e_out_1",
        "src_token": "token_B",
        "dst_token": "token_C",
        "amount_inr": 9999.0,
        "delta_t_sec": 60.0,
        "event_ts": (base_t + timedelta(seconds=60)).isoformat()
    }

    assert engine.ingest(e1) is True
    assert engine.ingest(e2) is True

    feat_b = engine.compute_node_features("token_B")
    expected_v_p = 0.7160
    assert abs(feat_b.v_p - expected_v_p) < 1e-3, f"Expected V_p ~ {expected_v_p}, got {feat_b.v_p}"
    assert feat_b.mean_holding_time_sec == 60.0


def test_hand_computed_entropy_out_and_in():
    """Verify Recipient/Sender Distribution Entropy H_out and H_in matches exact hand arithmetic.

    Arithmetic Specification:
    -------------------------
    Formula: H(u) = - sum(p_i * log2(p_i))

    1. Out-entropy H_out for Node U:
       Outflows from U to 3 recipients:
         U -> V1: Amount = 2,000 INR
         U -> V2: Amount = 2,000 INR
         U -> V3: Amount = 4,000 INR
       Total outbound = 8,000 INR
       p(V1) = 2000 / 8000 = 0.25  => log2(0.25) = -2.0
       p(V2) = 2000 / 8000 = 0.25  => log2(0.25) = -2.0
       p(V3) = 4000 / 8000 = 0.50  => log2(0.50) = -1.0
       H_out = - (0.25*(-2) + 0.25*(-2) + 0.50*(-1))
             = - (-0.5 - 0.5 - 0.5)
             = 1.5000 bits

    2. In-entropy H_in for Node X:
       Inflows to X from 4 senders:
         W1 -> X: Amount = 1,000 INR
         W2 -> X: Amount = 1,000 INR
         W3 -> X: Amount = 1,000 INR
         W4 -> X: Amount = 1,000 INR
       Total inbound = 4,000 INR
       q(Wi) = 1000 / 4000 = 0.25 each for 4 senders
       H_in = - 4 * (0.25 * log2(0.25)) = - 4 * (0.25 * (-2.0)) = 2.0000 bits
    """
    engine = TemporalGraphEngine(window_seconds=3600)
    base_t = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)

    # 1. Out-entropy test edges
    engine.ingest({"edge_id": "u1", "src_token": "node_U", "dst_token": "node_V1", "amount_inr": 2000.0, "event_ts": base_t.isoformat()})
    engine.ingest({"edge_id": "u2", "src_token": "node_U", "dst_token": "node_V2", "amount_inr": 2000.0, "event_ts": base_t.isoformat()})
    engine.ingest({"edge_id": "u3", "src_token": "node_U", "dst_token": "node_V3", "amount_inr": 4000.0, "event_ts": base_t.isoformat()})

    feat_u = engine.compute_node_features("node_U")
    assert abs(feat_u.h_out - 1.5000) < 1e-4, f"Expected H_out = 1.5000, got {feat_u.h_out}"

    # 2. In-entropy test edges
    for i in range(1, 5):
        engine.ingest({"edge_id": f"x{i}", "src_token": f"node_W{i}", "dst_token": "node_X", "amount_inr": 1000.0, "event_ts": base_t.isoformat()})

    feat_x = engine.compute_node_features("node_X")
    assert abs(feat_x.h_in - 2.0000) < 1e-4, f"Expected H_in = 2.0000, got {feat_x.h_in}"


def test_statutory_threshold_filter():
    """Verify that transactions below INR 1,000 are rejected while >= 1,000 are ingested."""
    engine = TemporalGraphEngine(rbi_threshold_inr=1000.0)

    # Edge below threshold: INR 950
    below_edge = {
        "edge_id": "below_1",
        "src_token": "tok_sub",
        "dst_token": "tok_dst",
        "amount_inr": 950.0,
        "event_ts": "2026-11-22T10:00:00Z"
    }
    assert engine.ingest(below_edge) is False
    assert engine.edge_count == 0
    assert engine.node_count == 0

    # Edge via log_amount representation below threshold: log(1 + 999) = 6.907755
    below_log_edge = {
        "edge_id": "below_2",
        "src_token": "tok_sub2",
        "dst_token": "tok_dst2",
        "log_amount": math.log(1.0 + 999.0),
        "event_ts": "2026-11-22T10:00:01Z"
    }
    assert engine.ingest(below_log_edge) is False

    # Edge exactly at threshold: INR 1,000
    at_threshold = {
        "edge_id": "at_1",
        "src_token": "tok_valid",
        "dst_token": "tok_dst",
        "amount_inr": 1000.0,
        "event_ts": "2026-11-22T10:00:02Z"
    }
    assert engine.ingest(at_threshold) is True
    assert engine.edge_count == 1
    assert engine.node_count == 2


def test_sliding_window_eviction():
    """Verify that edges older than window_seconds are evicted and isolated nodes pruned."""
    engine = TemporalGraphEngine(window_seconds=3600)  # 1 hour window
    t0 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)

    # Ingest edge 1 at t=0
    engine.ingest({
        "edge_id": "old_edge",
        "src_token": "tok_isolated_1",
        "dst_token": "tok_isolated_2",
        "amount_inr": 5000.0,
        "event_ts": t0.isoformat()
    })
    assert engine.edge_count == 1
    assert engine.node_count == 2

    # Advance time by 3601 seconds (t = t0 + 3601s)
    t1 = t0 + timedelta(seconds=3601)
    engine.ingest({
        "edge_id": "new_edge",
        "src_token": "tok_active_1",
        "dst_token": "tok_active_2",
        "amount_inr": 7000.0,
        "event_ts": t1.isoformat()
    })

    # The old edge should have been evicted, and isolated nodes removed
    assert engine.edge_count == 1
    assert engine.node_count == 2
    assert not engine.graph.has_edge("tok_isolated_1", "tok_isolated_2")
    assert not engine.graph.has_node("tok_isolated_1")
    assert engine.graph.has_node("tok_active_1")


def test_2hop_aggregation():
    """Verify 2-hop neighborhood aggregation counts and volumes."""
    # Chain: P -> Q -> R -> S
    engine = TemporalGraphEngine(window_seconds=3600)
    t = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc).isoformat()

    engine.ingest({"edge_id": "e_pq", "src_token": "P", "dst_token": "Q", "amount_inr": 5000.0, "event_ts": t})
    engine.ingest({"edge_id": "e_qr", "src_token": "Q", "dst_token": "R", "amount_inr": 4000.0, "event_ts": t})
    engine.ingest({"edge_id": "e_rs", "src_token": "R", "dst_token": "S", "amount_inr": 3000.0, "event_ts": t})

    # For node Q:
    # Upstream: 1-hop = {P}, 2-hop = {P} -> distinct upstream = 1
    # Downstream: 1-hop = {R}, 2-hop = {R, S} -> distinct downstream = 2
    # Inbound 2-hop volume: P has no in-edges -> 0.0
    # Outbound 2-hop volume: R -> S is 3000.0
    feat_q = engine.compute_node_features("Q")
    assert feat_q.distinct_upstream_2hop == 1
    assert feat_q.distinct_downstream_2hop == 2
    assert feat_q.inbound_volume_2hop_inr == 0.0
    assert feat_q.outbound_volume_2hop_inr == 3000.0

    # For node R:
    # Upstream: 1-hop = {Q}, 2-hop = {P, Q} -> distinct upstream = 2
    # Inbound 2-hop volume: P -> Q is 5000.0
    feat_r = engine.compute_node_features("R")
    assert feat_r.distinct_upstream_2hop == 2
    assert feat_r.inbound_volume_2hop_inr == 5000.0


def test_edge_cases():
    """Verify edge case handling: zero inflow, single edge, parallel edges, out-of-order timestamps."""
    engine = TemporalGraphEngine(window_seconds=3600)
    t0 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Single edge: H_out = 0.0, H_in = 0.0
    engine.ingest({"edge_id": "single", "src_token": "src_single", "dst_token": "dst_single", "amount_inr": 2000.0, "event_ts": t0.isoformat()})
    f_src = engine.compute_node_features("src_single")
    f_dst = engine.compute_node_features("dst_single")
    assert f_src.h_out == 0.0
    assert f_src.v_p == 0.0  # Zero inflow => V_p = 0.0
    assert f_dst.h_in == 0.0
    assert f_dst.v_p == 0.0  # Zero outflow => V_p = 0.0

    # 2. Parallel edges between same pair
    engine.ingest({"edge_id": "p1", "src_token": "pair_A", "dst_token": "pair_B", "amount_inr": 1500.0, "event_ts": t0.isoformat()})
    engine.ingest({"edge_id": "p2", "src_token": "pair_A", "dst_token": "pair_B", "amount_inr": 2500.0, "event_ts": t0.isoformat()})
    f_pair_a = engine.compute_node_features("pair_A")
    assert f_pair_a.out_degree == 2
    assert f_pair_a.out_volume_inr == 4000.0
    assert f_pair_a.h_out == 0.0  # Still single counterparty

    # 3. Out-of-order timestamp insertion within window
    t_past = t0 - timedelta(seconds=100)
    success = engine.ingest({"edge_id": "past_1", "src_token": "tok_past", "dst_token": "dst_single", "amount_inr": 1200.0, "event_ts": t_past.isoformat()})
    assert success is True


def test_subgraph_extraction():
    """Verify ego subgraph extraction with radius and max_nodes cap."""
    engine = TemporalGraphEngine(window_seconds=3600)
    t0 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc).isoformat()

    # Create star network around target
    for i in range(10):
        engine.ingest({"edge_id": f"in_{i}", "src_token": f"sender_{i}", "dst_token": "target_X", "amount_inr": 1500.0, "source_bank_id": "BANK_B", "event_ts": t0})
        engine.ingest({"edge_id": f"out_{i}", "src_token": "target_X", "dst_token": f"recip_{i}", "amount_inr": 1500.0, "source_bank_id": "BANK_C", "event_ts": t0})

    # Extract subgraph with max_nodes cap = 5
    sub = engine.get_subgraph("target_X", radius=1, max_nodes=5)
    assert sub["target_token"] == "target_X"
    assert sub["node_count"] == 5
    assert sub["nodes"][0]["token"] == "target_X"
    assert sub["nodes"][0]["is_target"] is True
    assert sub["nodes"][0]["hop_distance"] == 0
    assert len(sub["edges"]) > 0
    assert "source_bank_id" in sub["edges"][0]
    assert sub["edges"][0]["source_bank_id"] in ["BANK_B", "BANK_C"]

    # Missing node subgraph
    empty_sub = engine.get_subgraph("non_existent_token")
    assert empty_sub["node_count"] == 0


def test_konnagar_scam_vs_durga_puja_velocity():
    """Verify high V_p for Konnagar mule vs zero V_p for Durga Puja merchant."""
    engine = TemporalGraphEngine(window_seconds=3600, decay_lambda=0.00385, epsilon=1.0)
    t0 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Konnagar Scam Mule (Hop 2):
    # Inflow ₹500,000 from Hop 1
    engine.ingest({
        "edge_id": "konn_hop1_to_hop2",
        "src_token": "konn_hop1_victim",
        "dst_token": "konn_hop2_mule",
        "amount_inr": 500000.0,
        "delta_t_sec": 300.0,
        "event_ts": t0.isoformat()
    })
    # Fast outflow ₹500,000 to Hop 3 within 57 seconds
    engine.ingest({
        "edge_id": "konn_hop2_to_hop3",
        "src_token": "konn_hop2_mule",
        "dst_token": "konn_hop3_layer",
        "amount_inr": 500000.0,
        "delta_t_sec": 57.0,
        "event_ts": (t0 + timedelta(seconds=57)).isoformat()
    })

    # 2. Durga Puja Kirana Merchant (Benign accumulator):
    # Inflow: 25 individual retail customer payments between ₹1,000 and ₹4,000
    for i in range(25):
        amt = 1000.0 + (i * 100.0)
        engine.ingest({
            "edge_id": f"puja_cust_{i}",
            "src_token": f"customer_{i}",
            "dst_token": "kirana_merchant_puja",
            "amount_inr": amt,
            "delta_t_sec": 120.0,
            "event_ts": (t0 + timedelta(seconds=i * 30)).isoformat()
        })
    # Notice: Merchant has ZERO outward pass-through in this window

    feat_mule = engine.compute_node_features("konn_hop2_mule")
    feat_merchant = engine.compute_node_features("kirana_merchant_puja")

    # Mule must have high V_p (> 0.70)
    assert feat_mule.v_p > 0.70, f"Expected mule V_p > 0.70, got {feat_mule.v_p}"
    assert feat_mule.mean_holding_time_sec == 57.0

    # Benign merchant must have V_p == 0.0 (zero sweep-out)
    assert feat_merchant.v_p == 0.0, f"Expected merchant V_p == 0.0, got {feat_merchant.v_p}"
    assert feat_merchant.in_degree == 25
    assert feat_merchant.out_degree == 0


def test_replay_from_risk_relay_db():
    """Verify streaming replay from risk_relay.db populates multigraph and features."""
    db_path = "data/central/risk_relay.db"
    if not os.path.exists(db_path):
        pytest.skip(f"risk_relay.db not found at {db_path}")

    engine = TemporalGraphEngine(window_seconds=3600)
    ingested = engine.replay_from_db(db_path=db_path, batch_size=2000)

    assert ingested > 0, "Expected at least one edge ingested from database"
    assert engine.node_count > 0, "Expected active nodes after replay"
    assert engine.edge_count > 0, "Expected active edges in sliding window"

    # Compute features for a sample node
    sample_node = next(iter(engine.graph.nodes()))
    feat = engine.compute_node_features(sample_node)
    assert feat.token == sample_node
    assert feat.feature_version in ["features_v1", "v1.0"]


def test_graph_edge_cases_comprehensive():
    """Verify robust handling of invalid edges, missing timestamps, NaN, empty references, and self-loops."""
    engine = TemporalGraphEngine(window_seconds=3600)
    valid_ts = "2026-11-22T10:00:00Z"

    # 1. Missing required keys
    assert engine.ingest({"edge_id": "e_miss"}) is False
    assert engine.ingest({"src_token": "A", "dst_token": "B"}) is False

    # 2. Empty string account references
    assert engine.ingest({"edge_id": "e_empty_src", "src_token": "", "dst_token": "tok_B", "amount_inr": 5000.0, "event_ts": valid_ts}) is False
    assert engine.ingest({"edge_id": "e_empty_dst", "src_token": "tok_A", "dst_token": "   ", "amount_inr": 5000.0, "event_ts": valid_ts}) is False

    # 3. Self-loops (src == dst)
    assert engine.ingest({"edge_id": "e_self", "src_token": "tok_A", "dst_token": "tok_A", "amount_inr": 5000.0, "event_ts": valid_ts}) is False

    # 4. Zero and negative amounts
    assert engine.ingest({"edge_id": "e_zero", "src_token": "tok_A", "dst_token": "tok_B", "amount_inr": 0.0, "event_ts": valid_ts}) is False
    assert engine.ingest({"edge_id": "e_neg", "src_token": "tok_A", "dst_token": "tok_B", "amount_inr": -5000.0, "event_ts": valid_ts}) is False

    # 5. NaN and Infinite amounts
    assert engine.ingest({"edge_id": "e_nan", "src_token": "tok_A", "dst_token": "tok_B", "amount_inr": float("nan"), "event_ts": valid_ts}) is False
    assert engine.ingest({"edge_id": "e_inf", "src_token": "tok_A", "dst_token": "tok_B", "amount_inr": float("inf"), "event_ts": valid_ts}) is False

    # 6. Invalid timestamp formats
    assert engine.ingest({"edge_id": "e_bad_ts", "src_token": "tok_A", "dst_token": "tok_B", "amount_inr": 5000.0, "event_ts": "not-a-timestamp"}) is False

    # 7. Unobserved / isolated token queries
    feat_unseen = engine.compute_node_features("unobserved_token")
    assert feat_unseen.v_p == 0.0
    assert feat_unseen.in_degree == 0
    assert feat_unseen.out_degree == 0
    assert feat_unseen.h_out == 0.0

    sub_unseen = engine.get_subgraph("unobserved_token")
    assert sub_unseen["node_count"] == 0
    assert sub_unseen["edge_count"] == 0


def test_cyclic_and_large_transfers():
    """Verify cycle resolution (A -> B -> C -> A) and large transaction stability."""
    engine = TemporalGraphEngine(window_seconds=3600)
    t0 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Cyclic transfer: Ring A -> B -> C -> A
    engine.ingest({"edge_id": "c_ab", "src_token": "C_A", "dst_token": "C_B", "amount_inr": 10000.0, "delta_t_sec": 60.0, "event_ts": t0.isoformat()})
    engine.ingest({"edge_id": "c_bc", "src_token": "C_B", "dst_token": "C_C", "amount_inr": 10000.0, "delta_t_sec": 60.0, "event_ts": (t0 + timedelta(seconds=60)).isoformat()})
    engine.ingest({"edge_id": "c_ca", "src_token": "C_C", "dst_token": "C_A", "amount_inr": 10000.0, "delta_t_sec": 60.0, "event_ts": (t0 + timedelta(seconds=120)).isoformat()})

    feat_b = engine.compute_node_features("C_B")
    assert feat_b.v_p > 0.0
    assert feat_b.in_degree == 1
    assert feat_b.out_degree == 1
    # 2-hop checks in cycle: C_B upstream includes C_A and C_C; downstream includes C_C and C_A
    assert feat_b.distinct_upstream_2hop == 2
    assert feat_b.distinct_downstream_2hop == 2

    # Ego subgraph must handle cycle cleanly without infinite recursion
    sub_cycle = engine.get_subgraph("C_B", radius=2, max_nodes=10)
    assert sub_cycle["node_count"] == 3
    assert len(sub_cycle["edges"]) == 3

    # 2. Large transaction values (₹1,000,000,000 = ₹100 Crore)
    large_edge = {
        "edge_id": "e_crore_100",
        "src_token": "tok_institutional",
        "dst_token": "tok_treasury",
        "amount_inr": 1_000_000_000.0,
        "event_ts": (t0 + timedelta(seconds=180)).isoformat()
    }
    assert engine.ingest(large_edge) is True
    feat_inst = engine.compute_node_features("tok_institutional")
    assert feat_inst.out_volume_inr == 1_000_000_000.0
    assert abs(feat_inst.log_out_volume - math.log(1.0 + 1_000_000_000.0)) < 1e-3

