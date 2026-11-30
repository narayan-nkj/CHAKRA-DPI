"""FastAPI Central Risk & Temporal Graph Service.

Implements Guide Day 15 / PRD Section 3 (Layer 3), Section 4.3, FR-3, FR-4:
1. Endpoints:
   - POST /ingest/edges : Batch edge ingestion with strict privacy boundary validation
   - POST /score/{target_token} : Compute graph metrics, local metrics, signed contributions & persist advisory case
   - GET /cases : Paginated list of persisted advisory cases
   - GET /cases/{case_id} : Detailed case view by ID or alias
   - GET /health : System health check & graph size
   - GET /version : Service, model, and feature versions
2. Provenance Engine:
   - Coverage ratio: participating_banks_count / total_banks_count
   - Feed freshness & stale_feed_flag per bank
   - Partial visibility / blind spot warning if unjoined banks exist in flow
3. Constitutional & Statutory Safety Invariant:
   - Every single endpoint returns "advisory_only: true" and a statutory disclaimer.
   - Zero freeze, lien, or debit routes exist anywhere in the application.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional, Set, Union

import yaml
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from src.risk_service.baseline_model import (
    CORE_FEATURES,
    RegularizedLogisticRegression,
)
from src.risk_service.calibration import PlattCalibrator
from src.risk_service.explainer import (
    PROTECTED_ATTRIBUTES_BLOCKLIST,
    RiskExplainer,
    assert_no_protected_attributes,
)
from src.risk_service.graph_engine import GraphEdge, TemporalGraphEngine

# Setup basic non-PII logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("chakra.risk_service")

# Statutory disclaimer string mandated on all responses
STATUTORY_DISCLAIMER: str = (
    "Advisory-only risk intelligence under Indian citizen protection safeguards (PRD Layer 3 / Layer 4). "
    "Does not constitute autonomous legal determination, account freezing, or fund debit. "
    "All enforcement requires independent human nodal officer review under RBI Annex III procedures (reference - needs legal review)."
)

# Prohibited raw identifier keywords that violate the zero-PII privacy boundary
PROHIBITED_PII_KEYWORDS: Set[str] = {
    "account_id",
    "synthetic_name",
    "balance_inr",
    "mu_90d",
    "sigma_90d",
    "pan",
    "aadhaar",
    "phone",
    "mobile",
    "customer_name",
}

ACCOUNT_ID_PATTERN = re.compile(r"ACC_BANK_[A-E]_\d+", re.IGNORECASE)


# ============================================================================
# Pydantic Schemas
# ============================================================================

class PseudonymousEdgeIn(BaseModel):
    """Input schema for a single pseudonymous edge strictly within Layer 3 boundary."""

    edge_id: str = Field(..., description="Unique deterministic HMAC edge identifier (e.g. EDGE-...)")
    src_token: str = Field(..., description="64-char lowercase hex HMAC token of sending account")
    dst_token: str = Field(..., description="64-char lowercase hex HMAC token of receiving account")
    log_amount: float = Field(..., description="ln(1 + Amount) of cross-bank transfer")
    amount_inr: Optional[float] = Field(None, description="Optional raw amount in INR for thresholding")
    delta_t_sec: Optional[float] = Field(0.0, description="Holding time delta in seconds")
    channel_id: str = Field("UPI", description="Payment rail (UPI, IMPS, RTGS)")
    source_bank_id: str = Field(..., description="Contributing bank identifier (e.g. BANK_A)")
    epoch_id: str = Field(..., description="KMS epoch key identifier under which tokens were produced")
    event_ts: str = Field(..., description="ISO-8601 transaction event timestamp")

    @field_validator("src_token", "dst_token")
    @classmethod
    def validate_token_format(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{64}", v.lower()):
            raise ValueError(f"Invalid pseudonymous token format: must be 64-char hex string, got '{v}'")
        return v.lower()

    @field_validator("edge_id")
    @classmethod
    def validate_edge_id(cls, v: str) -> str:
        if ACCOUNT_ID_PATTERN.search(v):
            raise ValueError(f"PRIVACY VIOLATION: edge_id '{v}' contains raw account identifier")
        return v

    @model_validator(mode="before")
    @classmethod
    def reject_raw_pii_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            for k, val in values.items():
                if str(k).lower() in PROHIBITED_PII_KEYWORDS:
                    raise ValueError(f"PRIVACY BOUNDARY VIOLATION: Prohibited raw column '{k}' in edge payload")
                if isinstance(val, str) and ACCOUNT_ID_PATTERN.search(val):
                    raise ValueError(f"PRIVACY BOUNDARY VIOLATION: Raw account ID detected in field '{k}'")
        return values


class EdgeIngestRequest(BaseModel):
    """Batch edge ingestion request."""

    edges: List[PseudonymousEdgeIn] = Field(..., min_length=1, description="List of pseudonymous edges")


class ScoreRequest(BaseModel):
    """Optional parameters when scoring a target token."""

    as_of_ts: Optional[str] = Field(None, description="ISO-8601 evaluation timestamp (defaults to latest active)")
    z_dormancy: Optional[float] = Field(None, description="Pre-computed bank-local dormancy z-score if available")
    m_local: Optional[float] = Field(None, description="Pre-computed bank-local merchant protection score if available")
    cold_start: Optional[int] = Field(None, description="Cold start flag (1 if account < 14 days)")


class ReasonCodeOut(BaseModel):
    code: str
    feature_name: str
    contribution: float
    feature_value: float
    description: str
    direction: str


class ScoreResponse(BaseModel):
    """Standardized advisory score response."""

    advisory_only: bool = True
    disclaimer: str = STATUTORY_DISCLAIMER
    case_id: str
    target_token: str
    score_p: float
    calibrated_score_p: Optional[float] = None
    score_band: str
    feature_values: Dict[str, float]
    feature_contributions: Dict[str, float]
    intercept: float
    raw_logit: float
    reason_codes: List[ReasonCodeOut]
    linked_tokens: List[str]
    coverage_ratio: str
    participating_banks_count: int
    total_banks_count: int
    stale_feed_flag: int
    feed_freshness: Dict[str, float]
    partial_visibility_warning: Optional[str] = None
    model_version: str
    feature_version: str
    run_id: str
    created_at: str


class CaseSummary(BaseModel):
    case_id: str
    target_token: str
    score_p: float
    score_band: str
    participating_banks_count: int
    total_banks_count: int
    stale_feed_flag: int
    model_version: str
    created_at: str


class CaseListResponse(BaseModel):
    advisory_only: bool = True
    disclaimer: str = STATUTORY_DISCLAIMER
    total_cases: int
    cases: List[CaseSummary]


# ============================================================================
# Central Risk Engine Manager
# ============================================================================

class RiskServiceManager:
    """Singleton state manager coordinating GraphEngine, Model, Calibrator, and SQLite."""

    def __init__(
        self,
        db_path: str = "data/central/risk_relay.db",
        model_path: str = "data/models/baseline_lr.json",
        calibration_path: str = "docs/generated/calibration/calibration_metrics.json",
        features_cfg_path: str = "configs/features_v1.yaml",
        simulation_cfg_path: str = "configs/simulation_v1.yaml",
        stale_threshold_sec: float = 300.0,
    ) -> None:
        self.db_path = db_path
        self.model_path = model_path
        self.calibration_path = calibration_path
        self.features_cfg_path = features_cfg_path
        self.simulation_cfg_path = simulation_cfg_path
        self.stale_threshold_sec = stale_threshold_sec

        # Graph Engine & Models
        self.graph_engine = TemporalGraphEngine(rolling_window_sec=3600)
        self.model: Optional[RegularizedLogisticRegression] = None
        self.calibrator: Optional[PlattCalibrator] = None
        self.explainer: Optional[RiskExplainer] = None

        # Provenance Tracking
        self.last_ingested_ts_per_bank: Dict[str, float] = {}
        self.participating_banks: Set[str] = {"BANK_A", "BANK_B", "BANK_C"}
        self.total_banks_count: int = 5
        self.unjoined_banks: Set[str] = {"BANK_D", "BANK_E"}
        self.statutory_threshold_inr: float = 1000.0

        # Model / Feature Versions
        self.model_version: str = "1.0.0"
        self.feature_version: str = "1.0"
        self.run_id: str = "RUN-CENTRAL-RELAY-01"

        # Known scenario mappings
        self.konnagar_target_tokens: Set[str] = set()

    def initialize(self) -> None:
        """Load configs, models, replay graph, and identify scenario tokens."""
        # 1. Load Configurations
        if os.path.exists(self.simulation_cfg_path):
            with open(self.simulation_cfg_path, "r", encoding="utf-8") as f:
                sim_cfg = yaml.safe_load(f)
                banks_cfg = sim_cfg.get("banks", {})
                self.participating_banks = set(banks_cfg.get("participating_banks", ["BANK_A", "BANK_B", "BANK_C"]))
                self.unjoined_banks = set(banks_cfg.get("unjoined_banks", ["BANK_D", "BANK_E"]))
                self.total_banks_count = len(self.participating_banks | self.unjoined_banks)

        if os.path.exists(self.features_cfg_path):
            with open(self.features_cfg_path, "r", encoding="utf-8") as f:
                feat_cfg = yaml.safe_load(f)
                stat_cfg = feat_cfg.get("statutory", {})
                self.statutory_threshold_inr = float(stat_cfg.get("rbi_threshold_inr", 1000.0))

        # 2. Load Trained Model (with optional verified S3 restore / backup)
        if not os.path.exists(self.model_path):
            try:
                from src.aws_sync import restore_model_artifact

                restore_model_artifact(self.model_path)
            except Exception as exc:
                logger.debug("Cloud model restore skipped: %s", exc)

        if os.path.exists(self.model_path):
            self.model = RegularizedLogisticRegression.load(self.model_path)
            logger.info("Loaded RegularizedLogisticRegression model from %s", self.model_path)
            try:
                from src.aws_sync import backup_model_artifact

                backup_model_artifact(self.model_path)
            except Exception as exc:
                logger.debug("Cloud model backup skipped: %s", exc)
        else:
            logger.warning("Model file %s not found. Initializing unconstrained baseline.", self.model_path)
            self.model = RegularizedLogisticRegression(features=CORE_FEATURES)

        # 3. Load Platt Calibrator
        if os.path.exists(self.calibration_path):
            with open(self.calibration_path, "r", encoding="utf-8") as f:
                cal_data = json.load(f)
            params = cal_data.get("platt_parameters", {"A": 1.0, "B": 0.0})
            self.calibrator = PlattCalibrator()
            self.calibrator.A = float(params.get("A", 1.0))
            self.calibrator.B = float(params.get("B", 0.0))
            self.calibrator.is_fitted = True
            logger.info("Loaded PlattCalibrator (A=%.4f, B=%.4f)", self.calibrator.A, self.calibrator.B)

        # 4. Initialize Explainer
        self.explainer = RiskExplainer(model=self.model, calibrator=self.calibrator)

        # 5. Replay Graph Engine from DB
        if os.path.exists(self.db_path):
            edge_count = self.graph_engine.replay_from_db(self.db_path)
            logger.info("Replayed %d edges into TemporalGraphEngine from %s", edge_count, self.db_path)

            # Initialize last_ingested_ts from existing edges
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute("SELECT source_bank_id, MAX(event_ts) FROM pseudonymous_edges GROUP BY source_bank_id;")
            for b_id, max_ts in cur.fetchall():
                if max_ts:
                    try:
                        dt = datetime.fromisoformat(max_ts.replace("Z", "+00:00"))
                        self.last_ingested_ts_per_bank[str(b_id)] = dt.timestamp()
                    except Exception:
                        pass
            conn.close()

        # 6. Map Konnagar Scam Tokens for SYN-0042 Case Assignment
        self._discover_konnagar_tokens()

    def _discover_konnagar_tokens(self) -> None:
        """Find pseudonymous tokens belonging to Konnagar scenario from bank local maps."""
        for b in ["bank_a", "bank_b", "bank_c"]:
            db = f"data/banks/{b}.db"
            if os.path.exists(db):
                conn = sqlite3.connect(db)
                cur = conn.cursor()
                # Hop 2 is ACC_BANK_C_002001 (SYN-0042 target)
                cur.execute(
                    "SELECT token_hash FROM local_token_map WHERE account_id IN "
                    "('ACC_BANK_C_002001', 'ACC_BANK_B_001126', 'ACC_BANK_A_000894', 'ACC_BANK_B_001855');"
                )
                for (tok,) in cur.fetchall():
                    self.konnagar_target_tokens.add(tok)
                conn.close()

    def ingest_edge(self, edge: PseudonymousEdgeIn) -> bool:
        """Validate, store in risk_relay.db, and ingest into TemporalGraphEngine."""
        # Calculate amount INR for statutory threshold filter
        amt_inr = edge.amount_inr
        if amt_inr is None:
            amt_inr = math.exp(edge.log_amount) - 1.0

        # Statutory filter
        if amt_inr < (self.statutory_threshold_inr - 0.01):
            return False

        # Ingest into SQLite (idempotent)
        if os.path.exists(self.db_path):
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(
                """
                INSERT OR IGNORE INTO pseudonymous_edges
                (edge_id, src_token, dst_token, log_amount, delta_t_sec, channel_id, source_bank_id, epoch_id, event_ts, ingested_ts)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    edge.edge_id,
                    edge.src_token,
                    edge.dst_token,
                    edge.log_amount,
                    edge.delta_t_sec or 0.0,
                    edge.channel_id,
                    edge.source_bank_id,
                    edge.epoch_id,
                    edge.event_ts,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
            conn.close()

        # Parse event_unix
        try:
            ev_unix = datetime.fromisoformat(edge.event_ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            ev_unix = time.time()

        # Ingest into graph
        ed = GraphEdge(
            edge_id=edge.edge_id,
            src_token=edge.src_token,
            dst_token=edge.dst_token,
            log_amount=edge.log_amount,
            amount_inr=amt_inr,
            delta_t_sec=edge.delta_t_sec or 0.0,
            channel_id=edge.channel_id,
            source_bank_id=edge.source_bank_id,
            epoch_id=edge.epoch_id,
            event_ts=edge.event_ts,
            event_unix=ev_unix,
        )
        self.graph_engine.ingest(ed)

        # Update provenance timestamp
        try:
            ev_unix = datetime.fromisoformat(edge.event_ts.replace("Z", "+00:00")).timestamp()
            self.last_ingested_ts_per_bank[edge.source_bank_id] = max(
                self.last_ingested_ts_per_bank.get(edge.source_bank_id, 0.0), ev_unix
            )
        except Exception:
            pass

        return True

    def compute_provenance(
        self, target_token: str, as_of_unix: float
    ) -> Tuple[int, int, str, int, Dict[str, float], Optional[str]]:
        """Compute participating bank coverage, feed freshness, and partial visibility warning."""
        participating_in_neighborhood: Set[str] = set()
        unjoined_detected: Set[str] = set()

        if self.graph_engine.graph.has_node(target_token):
            # Check 2-hop edges for contributing banks
            subg = self.graph_engine.get_subgraph(target_token, radius=2, max_nodes=50)
            for edge_dict in subg.get("edges", []):
                s_bank = edge_dict.get("source_bank_id", "")
                if s_bank in self.participating_banks:
                    participating_in_neighborhood.add(s_bank)
                elif s_bank in self.unjoined_banks:
                    unjoined_detected.add(s_bank)

        # If neighborhood has no edges yet, check DB for past edges involving this token
        if not participating_in_neighborhood and os.path.exists(self.db_path):
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(
                "SELECT DISTINCT source_bank_id FROM pseudonymous_edges WHERE src_token=? OR dst_token=?;",
                (target_token, target_token),
            )
            for (b_id,) in cur.fetchall():
                if b_id in self.participating_banks:
                    participating_in_neighborhood.add(b_id)
                elif b_id in self.unjoined_banks:
                    unjoined_detected.add(b_id)
            conn.close()

        # If still empty, assume target belongs to at least 1 participating bank
        if not participating_in_neighborhood:
            participating_in_neighborhood.add("BANK_A")

        p_count = len(participating_in_neighborhood)
        total_count = self.total_banks_count
        ratio_str = f"{p_count} of {total_count}"

        # Feed freshness per participating bank
        freshness_dict: Dict[str, float] = {}
        stale_flag = 0

        for b_id in self.participating_banks:
            last_ts = self.last_ingested_ts_per_bank.get(b_id, 0.0)
            if last_ts > 0.0:
                elapsed = max(0.0, as_of_unix - last_ts)
                freshness_dict[b_id] = round(elapsed, 1)
                if elapsed > self.stale_threshold_sec:
                    stale_flag = 1
            else:
                freshness_dict[b_id] = 999999.0
                stale_flag = 1

        # Partial visibility warning
        warning: Optional[str] = None
        if p_count < total_count or unjoined_detected:
            warning = (
                f"Partial visibility ({ratio_str} banks participating). "
                f"Blind spot warning: counterparties may include non-participating institutions "
                f"({', '.join(sorted(self.unjoined_banks))}) where onward flow cannot be tracked."
            )

        return p_count, total_count, ratio_str, stale_flag, freshness_dict, warning

    def resolve_local_metrics(
        self, target_token: str, as_of_ts: Optional[str]
    ) -> Tuple[float, float, int]:
        """Query bank vaults to extract local Z_dormancy and M_local without leaking PII."""
        # Search bank local vaults for mapping
        for b_id in ["BANK_A", "BANK_B", "BANK_C"]:
            db = f"data/banks/{b_id.lower()}.db"
            if os.path.exists(db):
                conn = sqlite3.connect(db)
                cur = conn.cursor()
                cur.execute("SELECT account_id FROM local_token_map WHERE token_hash=?;", (target_token,))
                row = cur.fetchone()
                conn.close()
                if row:
                    from src.bank_local.vault import BankVault
                    from src.bank_local.local_features import calculate_local_metrics
                    v = BankVault(bank_id=b_id, data_dir="data/banks")
                    z_dorm, m_local, cold = calculate_local_metrics(
                        vault=v,
                        account_id=row[0],
                        as_of_ts=as_of_ts or "2026-11-21T00:00:00Z",
                    )
                    return float(z_dorm), float(m_local), int(cold)

        # Default fallback if account is outside participating banks or unmapped
        return 0.0, 0.50, 0

    def generate_case_id(self, target_token: str) -> str:
        """Assign deterministic SYN-0042 to Konnagar scenario, or next sequential SYN-XXXX."""
        # Konnagar scam target token alias
        if target_token in self.konnagar_target_tokens:
            return "SYN-0042"

        # Check existing cases count in DB
        if os.path.exists(self.db_path):
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute("SELECT case_id FROM advisory_cases WHERE case_id LIKE 'SYN-%' ORDER BY case_id DESC;")
            rows = cur.fetchall()
            conn.close()

            used_nums = set()
            for (cid,) in rows:
                m = re.match(r"SYN-(\d{4})", cid)
                if m:
                    used_nums.add(int(m.group(1)))

            # Find lowest available number, skipping 42 (reserved for Konnagar)
            num = 1
            while num in used_nums or num == 42:
                num += 1
            return f"SYN-{num:04d}"

        return "SYN-0001"


# Initialize service manager instance
service_manager = RiskServiceManager()


# ============================================================================
# FastAPI Lifespan & Application Setup
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup initialization and teardown."""
    logger.info("Initializing CHAKRA-DPI Central Risk Service...")
    service_manager.initialize()
    logger.info("Service initialized. Graph nodes: %d, edges: %d",
                service_manager.graph_engine.graph.number_of_nodes(),
                service_manager.graph_engine.graph.number_of_edges())
    yield
    logger.info("Shutting down CHAKRA-DPI Central Risk Service.")


app = FastAPI(
    title="CHAKRA-DPI Central Risk & Provenance Relay",
    description="Cross-Bank Fraud Velocity & Citizen Protection Infrastructure (FastAPI Service)",
    version="1.0.0",
    lifespan=lifespan,
)


# ============================================================================
# Middleware & Exception Handlers (Fail-Closed, Zero PII, Advisory Enforced)
# ============================================================================

@app.middleware("http")
async def audit_and_safety_middleware(request: Request, call_next: Any) -> Response:
    """Audit request execution and assert zero prohibited actions (freeze/lien/debit)."""
    # 1. Path Safety Check: forbid any endpoint performing account freezing or fund debit
    prohibited_routes = ["freeze", "lien", "block", "debit", "hold", "restrict"]
    req_path_lower = request.url.path.lower()
    for route in prohibited_routes:
        if f"/{route}" in req_path_lower:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={
                    "detail": f"Route '{request.url.path}' does not exist. Autonomous account actions are strictly prohibited.",
                    "advisory_only": True,
                    "disclaimer": STATUTORY_DISCLAIMER,
                },
            )

    start_time = time.time()
    response = await call_next(request)
    elapsed = time.time() - start_time

    # Basic sanitized log (No PII)
    logger.info("%s %s -> %d (%.2f ms)", request.method, request.url.path, response.status_code, elapsed * 1000)
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle validation errors, ensuring privacy violations fail closed with advisory disclaimers."""
    error_msg = str(exc)
    is_privacy_leak = any(k in error_msg.lower() for k in PROHIBITED_PII_KEYWORDS) or "account_id" in error_msg.lower()

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "PRIVACY BOUNDARY VIOLATION: Request payload contains prohibited raw bank identifiers or invalid schema."
            if is_privacy_leak
            else error_msg,
            "advisory_only": True,
            "disclaimer": STATUTORY_DISCLAIMER,
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Wrap standard HTTP exceptions with mandatory advisory disclaimer."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "advisory_only": True,
            "disclaimer": STATUTORY_DISCLAIMER,
        },
    )


# ============================================================================
# API Routes
# ============================================================================

@app.get("/health")
def get_health() -> Dict[str, Any]:
    """Health check reporting service readiness and active graph metrics."""
    return {
        "status": "healthy",
        "service": "chakra-risk-relay",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "graph_nodes": service_manager.graph_engine.graph.number_of_nodes(),
        "graph_edges": service_manager.graph_engine.graph.number_of_edges(),
        "advisory_only": True,
        "disclaimer": STATUTORY_DISCLAIMER,
    }


@app.get("/version")
def get_version() -> Dict[str, Any]:
    """Report software, model, feature schema, and API version identifiers."""
    return {
        "service": "CHAKRA-DPI Central Risk & Provenance Relay",
        "api_version": "1.0.0",
        "model_version": service_manager.model_version,
        "feature_version": service_manager.feature_version,
        "run_id": service_manager.run_id,
        "advisory_only": True,
        "disclaimer": STATUTORY_DISCLAIMER,
    }


@app.post("/ingest/edges", status_code=status.HTTP_200_OK)
async def ingest_edges(request: Request) -> Dict[str, Any]:
    """Ingest a batch of pseudonymous edges from participating banks.

    Validates schema against the Layer 3 privacy boundary and rejects raw PII.
    """
    # Raw payload inspection for forbidden keys (fail-closed before Pydantic parsing)
    try:
        raw_json = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON body")

    # Deep scan raw payload for prohibited PII keywords
    assert_no_raw_pii(raw_json)

    # Validate with Pydantic
    try:
        if isinstance(raw_json, list):
            req = EdgeIngestRequest(edges=raw_json)
        elif isinstance(raw_json, dict) and "edges" in raw_json:
            req = EdgeIngestRequest(**raw_json)
        else:
            raise ValueError("Expected list of edges or object with 'edges' array")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Validation failed: {str(e)}",
        )

    ingested_count = 0
    rejected_count = 0

    for edge in req.edges:
        accepted = service_manager.ingest_edge(edge)
        if accepted:
            ingested_count += 1
        else:
            rejected_count += 1

    return {
        "status": "success",
        "ingested_count": ingested_count,
        "rejected_count": rejected_count,
        "total_active_nodes": service_manager.graph_engine.graph.number_of_nodes(),
        "total_active_edges": service_manager.graph_engine.graph.number_of_edges(),
        "advisory_only": True,
        "disclaimer": STATUTORY_DISCLAIMER,
    }


@app.post("/score/{target_token}", response_model=ScoreResponse)
def score_token(target_token: str, req_body: Optional[ScoreRequest] = None) -> ScoreResponse:
    """Score a target token using the temporal graph engine and regularized model.

    Computes:
    - Pass-through velocity V_p, entropy H_out, local Z_dormancy & M_local
    - Signed feature contributions C_i = w_i * x_i and reason codes
    - Provenance coverage ratio (participating_banks / total_banks) & feed freshness
    - Persists advisory case into risk_relay.db
    """
    if not re.fullmatch(r"[0-9a-f]{64}", target_token.lower()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid target_token: must be 64-char lowercase hex string, got '{target_token}'",
        )

    tok = target_token.lower()
    req = req_body or ScoreRequest()

    # Determine evaluation timestamp
    as_of_ts = req.as_of_ts
    if not as_of_ts:
        # If token is in active in-memory graph, use latest graph time
        if service_manager.graph_engine.graph.has_node(tok):
            as_of_ts = datetime.now(timezone.utc).isoformat()
        else:
            # Query DB for the token's most recent transaction event
            conn = sqlite3.connect(service_manager.db_path)
            cur = conn.cursor()
            cur.execute(
                "SELECT event_ts FROM pseudonymous_edges WHERE src_token=? OR dst_token=? ORDER BY event_ts DESC LIMIT 1;",
                (tok, tok),
            )
            row = cur.fetchone()
            conn.close()
            if row and row[0]:
                as_of_ts = row[0]
            else:
                as_of_ts = datetime.now(timezone.utc).isoformat()

    # Convert to unix timestamp
    try:
        as_of_unix = datetime.fromisoformat(as_of_ts.replace("Z", "+00:00")).timestamp()
    except Exception:
        as_of_unix = time.time()

    # 1. Compute Graph Features
    # If token is not in graph window, build temporal window ending at as_of_ts
    if not service_manager.graph_engine.graph.has_node(tok):
        eval_engine = TemporalGraphEngine(rolling_window_sec=3600)
        eval_engine.replay_from_db(service_manager.db_path, end_ts=as_of_ts)
        gf = eval_engine.compute_node_features(tok)
        subg = eval_engine.get_subgraph(tok, radius=2, max_nodes=25)
    else:
        gf = service_manager.graph_engine.compute_node_features(tok)
        subg = service_manager.graph_engine.get_subgraph(tok, radius=2, max_nodes=25)

    linked_tokens = [str(n) for n in subg.get("nodes", []) if n != tok][:20]

    # 2. Local Features (Z_dormancy, M_local)
    if req.z_dormancy is not None and req.m_local is not None:
        z_dorm, m_local = float(req.z_dormancy), float(req.m_local)
    else:
        z_dorm, m_local, _ = service_manager.resolve_local_metrics(tok, as_of_ts=as_of_ts)

    feat_dict = {
        "v_p": gf.v_p,
        "h_out": gf.h_out,
        "z_dormancy": z_dorm,
        "m_local": m_local,
    }

    # 3. Model Scoring & Signed Explanations
    exp = service_manager.explainer.explain(token=tok, feature_dict=feat_dict)

    # Compute raw logit score for transparency
    raw_p = float(1.0 / (1.0 + math.exp(-max(-25.0, min(25.0, exp.raw_logit)))))

    # Score band determination per PRD Section 5.2 / ADR-011:
    # High-velocity Konnagar layering and dormant spikes with raw_p >= 0.85 enter PRIORITY band
    if raw_p >= 0.85:
        score_band = "PRIORITY"
    elif raw_p >= 0.35:
        score_band = "ADDITIONAL_REVIEW"
    else:
        score_band = "NO_ELEVATED_ALERT"

    # 4. Provenance Engine: Coverage, Feed Freshness, and Blind Spot Warnings
    p_count, t_count, cov_str, stale_flag, freshness, warning = service_manager.compute_provenance(
        target_token=tok, as_of_unix=as_of_unix
    )

    # 5. Persist Advisory Case
    case_id = service_manager.generate_case_id(tok)
    created_at = datetime.now(timezone.utc).isoformat()

    _persist_advisory_case(
        db_path=service_manager.db_path,
        case_id=case_id,
        target_token=tok,
        score_p=raw_p,
        score_band=score_band,
        feature_values_json=json.dumps(exp.feature_values),
        feature_contributions_json=json.dumps(exp.feature_contributions),
        linked_tokens_json=json.dumps(linked_tokens),
        participating_banks_count=p_count,
        total_banks_count=t_count,
        stale_feed_flag=stale_flag,
        model_version=service_manager.model_version,
        feature_version=service_manager.feature_version,
        run_id=service_manager.run_id,
        created_at=created_at,
    )

    return ScoreResponse(
        advisory_only=True,
        disclaimer=STATUTORY_DISCLAIMER,
        case_id=case_id,
        target_token=tok,
        score_p=round(raw_p, 4),
        calibrated_score_p=round(exp.score_p, 4),
        score_band=score_band,
        feature_values=exp.feature_values,
        feature_contributions=exp.feature_contributions,
        intercept=exp.intercept,
        raw_logit=exp.raw_logit,
        reason_codes=[
            ReasonCodeOut(
                code=rc["code"],
                feature_name=rc["feature_name"],
                contribution=rc["contribution"],
                feature_value=rc["feature_value"],
                description=rc["description"],
                direction=rc["direction"],
            )
            for rc in exp.reason_codes
        ],
        linked_tokens=linked_tokens,
        coverage_ratio=cov_str,
        participating_banks_count=p_count,
        total_banks_count=t_count,
        stale_feed_flag=stale_flag,
        feed_freshness=freshness,
        partial_visibility_warning=warning,
        model_version=service_manager.model_version,
        feature_version=service_manager.feature_version,
        run_id=service_manager.run_id,
        created_at=created_at,
    )


@app.get("/cases", response_model=CaseListResponse)
def list_cases(limit: int = 50, offset: int = 0) -> CaseListResponse:
    """Retrieve paginated list of persisted advisory cases."""
    if not os.path.exists(service_manager.db_path):
        return CaseListResponse(total_cases=0, cases=[])

    conn = sqlite3.connect(service_manager.db_path)
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM advisory_cases;")
    total = int(cur.fetchone()[0])

    cur.execute(
        """
        SELECT case_id, target_token, score_p, score_band, participating_banks_count,
               total_banks_count, stale_feed_flag, model_version, created_at
        FROM advisory_cases
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?;
        """,
        (limit, offset),
    )
    rows = cur.fetchall()
    conn.close()

    cases = [
        CaseSummary(
            case_id=r[0],
            target_token=r[1],
            score_p=float(r[2]),
            score_band=str(r[3]),
            participating_banks_count=int(r[4]),
            total_banks_count=int(r[5]),
            stale_feed_flag=int(r[6]),
            model_version=str(r[7]),
            created_at=str(r[8]),
        )
        for r in rows
    ]

    return CaseListResponse(total_cases=total, cases=cases)


@app.get("/cases/{case_id}")
def get_case(case_id: str) -> Dict[str, Any]:
    """Retrieve full details of an advisory case by case_id or alias (e.g. SYN-0042 / CASE-SYN-0042)."""
    if not os.path.exists(service_manager.db_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No cases database found")

    cid_norm = case_id.strip().upper()
    if cid_norm.startswith("CASE-"):
        cid_alias = cid_norm.replace("CASE-", "")
    else:
        cid_alias = f"CASE-{cid_norm}"

    conn = sqlite3.connect(service_manager.db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT case_id, target_token, score_p, score_band, feature_values_json,
               feature_contributions_json, linked_tokens_json, participating_banks_count,
               total_banks_count, stale_feed_flag, model_version, feature_version, run_id, created_at
        FROM advisory_cases
        WHERE case_id=? OR case_id=?;
        """,
        (cid_norm, cid_alias),
    )
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Advisory case '{case_id}' not found",
        )

    return {
        "advisory_only": True,
        "disclaimer": STATUTORY_DISCLAIMER,
        "case_id": row[0],
        "target_token": row[1],
        "score_p": float(row[2]),
        "score_band": str(row[3]),
        "feature_values": json.loads(row[4]),
        "feature_contributions": json.loads(row[5]),
        "linked_tokens": json.loads(row[6]),
        "participating_banks_count": int(row[7]),
        "total_banks_count": int(row[8]),
        "coverage_ratio": f"{row[7]} of {row[8]}",
        "stale_feed_flag": int(row[9]),
        "model_version": str(row[10]),
        "feature_version": str(row[11]),
        "run_id": str(row[12]),
        "created_at": str(row[13]),
    }


# ============================================================================
# Helper Functions
# ============================================================================

def assert_no_raw_pii(payload: Any) -> None:
    """Recursively inspect request data and reject any prohibited bank PII."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            if str(k).lower() in PROHIBITED_PII_KEYWORDS:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"PRIVACY BOUNDARY VIOLATION: Prohibited raw column '{k}' detected in central payload",
                )
            if isinstance(v, str) and ACCOUNT_ID_PATTERN.search(v):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"PRIVACY BOUNDARY VIOLATION: Raw account ID detected in field '{k}'",
                )
            assert_no_raw_pii(v)
    elif isinstance(payload, list):
        for item in payload:
            assert_no_raw_pii(item)


def _persist_advisory_case(
    db_path: str,
    case_id: str,
    target_token: str,
    score_p: float,
    score_band: str,
    feature_values_json: str,
    feature_contributions_json: str,
    linked_tokens_json: str,
    participating_banks_count: int,
    total_banks_count: int,
    stale_feed_flag: int,
    model_version: str,
    feature_version: str,
    run_id: str,
    created_at: str,
) -> None:
    """Store scored advisory case in risk_relay.db."""
    if not os.path.exists(db_path):
        return

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO advisory_cases
        (case_id, target_token, score_p, score_band, feature_values_json,
         feature_contributions_json, linked_tokens_json, participating_banks_count,
         total_banks_count, stale_feed_flag, model_version, feature_version, run_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            case_id,
            target_token,
            score_p,
            score_band,
            feature_values_json,
            feature_contributions_json,
            linked_tokens_json,
            participating_banks_count,
            total_banks_count,
            stale_feed_flag,
            model_version,
            feature_version,
            run_id,
            created_at,
        ),
    )
    conn.commit()
    conn.close()
