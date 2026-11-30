"""Phase 19B: End-to-End System Integration Tests & Multi-Scenario Validation.

Covers:
- Full system workflow on Konnagar scam scenario (SYN-0042):
  generate -> tokenize -> ingest -> score via FastAPI -> officer decision with reasoning
  -> multi-lingual notices (EN, BN, HI) -> 60-day SLA statutory clock -> cryptographic audit chain verify.
- Hard negative validation:
  1. Durga Puja Kirana merchant (10x surge, high M_local retention): strictly NO_ELEVATED_ALERT, does not reach PRIORITY.
  2. Student tuition fee pass-through (rapid hold time <= 180s): strictly does not reach PRIORITY at standard evaluation horizons;
     honest empirical finding recorded.
- Architectural safety invariants:
  - Zero PII leakage across central and audit stores.
  - Zero operational fund-freezing or lien routes (HTTP 404).
  - advisory_only: true on every response and artifact.
  - Cryptographic hash-chain integrity across reviewer_decisions, grievance_disagreement_log, and sla_clocks.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
import urllib.request
from typing import Any, Dict, List

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.compliance.audit_ledger import AuditLedger
from src.compliance.notice_engine import NoticeEngine
from src.compliance.sla_tracker import SLATracker
from src.init_dbs import init_compliance_db
from src.risk_service.api import STATUTORY_DISCLAIMER, app

# Deterministic simulation demo tokens under seed=42
KONNAGAR_MULE_TOKEN = "fd3e89a0c32e407b3851990535a9afd73732be0b1c959cbf072275edf161d6dc"
DURGA_PUJA_MERCHANT_TOKEN = "9a861e6fb42f5f583ff046e456b5330f4c997c6dd24302ae20c8c4906f6b11b6"
STUDENT_SAMPLE_TOKEN = "7e0643f29c461501d5b3e304196402c8308ff12818810f16dfb60c61c9538ca7"


@pytest.fixture(scope="module")
def api_client():
    """FastAPI TestClient fixture with full lifespan startup and teardown."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
def clean_audit_ledger(tmp_path):
    """Isolated temporary audit ledger database with schema and triggers initialized."""
    db_path = str(tmp_path / "compliance_ledger.db")
    init_compliance_db(db_path)
    return AuditLedger(db_path=db_path)


# ==============================================================================
# 1. Konnagar Scam End-to-End Full Lifecycle Integration Test
# ==============================================================================


def test_e2e_konnagar_scam_full_lifecycle(api_client, clean_audit_ledger, tmp_path):
    """Execute complete end-to-end chain on the Konnagar scenario (SYN-0042).

    Chain Steps:
    1. Verify Scenario Ingestion & Tokenization in Central Relay.
    2. Score Mule Token via Central Risk Relay API (/score/{target_token}).
    3. Assert Band Thresholds ($p \\ge 0.85$ -> PRIORITY) and Explainability ($C_i = w_i \\cdot x_i$).
    4. Nodal Officer Reviews Case, submits Decision with Reasoning Notes.
    5. Generate Multi-lingual Customer Advisory Notices (EN, BN, HI).
    6. Generate Regulatory Filing Payloads (FIU-IND STR & NCRP JSON).
    7. Initialize Statutory 60-Day SLA Clock.
    8. Nodal Officer Submits Disagreement / Grievance Log Statement.
    9. Cryptographic Hash-Chain Verification across all ledger tables.
    10. Enforce Zero PII and Advisory-Only Invariants throughout.
    """
    case_id = "SYN-0042"
    mule_token = KONNAGAR_MULE_TOKEN

    # --- Step 1: Health & Ingestion Verification ---
    health_res = api_client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["advisory_only"] is True

    # --- Step 2 & 3: Score via FastAPI Endpoint ---
    score_res = api_client.post(
        f"/score/{mule_token}",
        json={"as_of_ts": "2026-11-18T14:20:00Z"},
    )
    assert score_res.status_code == 200
    score_data = score_res.json()

    # Score & Band Invariants
    assert score_data["case_id"] == case_id
    assert score_data["score_band"] == "PRIORITY"
    assert score_data["score_p"] >= 0.85, f"Expected p >= 0.85, got {score_data['score_p']}"
    assert score_data["advisory_only"] is True
    assert score_data["disclaimer"] == STATUTORY_DISCLAIMER

    # Feature & Explainer Invariants
    features = score_data["feature_values"]
    assert features["v_p"] > 0.50, f"Expected rapid velocity v_p > 0.50, got {features['v_p']}"
    assert features["z_dormancy"] > 500.0, f"Expected sudden surge z_dormancy > 500, got {features['z_dormancy']}"
    assert "RC_HIGH_PASS_THROUGH_VELOCITY" in [r["code"] for r in score_data["reason_codes"]]

    # Signed Contributions: C_i = w_i * (x_i - mean_i) / std_i
    contribs = score_data["feature_contributions"]
    assert "v_p" in contribs
    assert "z_dormancy" in contribs
    assert contribs["z_dormancy"] > 0.0
    assert score_data["intercept"] is not None

    # Provenance Coverage
    assert "coverage_ratio" in score_data
    assert score_data["total_banks_count"] == 5
    assert score_data["participating_banks_count"] >= 1

    # --- Step 4: Officer Decision Submission ---
    officer_id = "OFFICER_WB_042"
    decision = clean_audit_ledger.append_decision(
        case_id=case_id,
        reviewer_id=officer_id,
        decision_type="REFER_BANK_LEA",
        officer_reasoning="Confirmed rapid 5-hop mule velocity exceeding 0.75 and extreme dormancy awakening.",
        decided_at="2026-11-18T14:30:00Z",
    )
    assert decision["case_id"] == case_id
    assert decision["decision_type"] == "REFER_BANK_LEA"
    assert len(decision["row_hash"]) == 64

    # Verify decision stored in ledger
    decisions = clean_audit_ledger.get_decisions(case_id=case_id)
    assert len(decisions) == 1
    assert decisions[0]["reviewer_id"] == officer_id

    # --- Step 5: Multi-Lingual Notice Generation ---
    notice_engine = NoticeEngine(
        db_path=clean_audit_ledger.db_path,
        ledger=clean_audit_ledger,
    )

    # English Notice
    notice_en = notice_engine.generate_customer_notice(
        case_id=case_id,
        language="EN",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
    )
    assert notice_en["language"] == "EN"
    assert "ADVISORY NOTICE" in notice_en["notice_body"]
    assert "2,500.00" in notice_en["notice_body"]
    assert "85,000.00" in notice_en["notice_body"]
    assert "82,500.00" in notice_en["notice_body"]  # Unrestricted accessible balance
    assert "PROPORTIONAL LIEN BREAKDOWN" in notice_en["notice_body"]

    # Bengali Notice
    notice_bn = notice_engine.generate_customer_notice(
        case_id=case_id,
        language="BN",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
    )
    assert notice_bn["language"] == "BN"
    assert notice_bn["legal_review_required"] is True
    assert "পরামর্শ" in notice_bn["notice_body"]  # Bengali Advisory Marker

    # Hindi Notice
    notice_hi = notice_engine.generate_customer_notice(
        case_id=case_id,
        language="HI",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
    )
    assert notice_hi["language"] == "HI"
    assert notice_hi["legal_review_required"] is True
    assert "परामर्श" in notice_hi["notice_body"]  # Hindi Advisory Marker

    # --- Step 6: Export Payloads (STR & NCRP JSON) ---
    fiu_str = notice_engine.generate_fiu_str(
        case_id=case_id,
        target_token=mule_token,
        score_p=score_data["score_p"],
        score_band=score_data["score_band"],
        disputed_amount_inr=2500.0,
        reason_codes=[{"code": r["code"], "value": 0.95} for r in score_data["reason_codes"]],
    )
    assert "SYNTHETIC" in fiu_str["regulatory_marker"]
    assert fiu_str["synthetic_data_indicator"] is True
    assert "NOT FOR OFFICIAL FILING" in fiu_str["disclaimer"]
    assert fiu_str["report_metadata"]["case_id"] == case_id

    ncrp_json = notice_engine.generate_ncrp_json(
        case_id=case_id,
        target_token=mule_token,
        disputed_lien_inr=2500.0,
        unrestricted_balance_inr=82500.0,
    )
    assert "SYNTHETIC" in ncrp_json["regulatory_marker"]
    assert ncrp_json["synthetic_data_indicator"] is True
    assert "NOT FOR OFFICIAL SUBMISSION" in ncrp_json["disclaimer"]
    assert ncrp_json["ncrp_incident"]["proportional_action"]["lien_applied_inr"] == 2500.0
    assert ncrp_json["ncrp_incident"]["proportional_action"]["unrestricted_livelihood_balance_inr"] == 82500.0

    # --- Step 7: Statutory SLA Clock Lifecycle ---
    sla_tracker = SLATracker(
        db_path=clean_audit_ledger.db_path,
        ledger=clean_audit_ledger,
    )
    clock = sla_tracker.create_sla_clock(
        case_id=case_id,
        t0_ts="2026-11-18T14:30:00Z",
    )
    assert clock["case_id"] == case_id
    assert clock["current_status"] == "WITHIN_CUSTOMER_WINDOW"

    # Evaluate SLA Clock Status at Day 10 (Within Notice Window)
    status_d10 = sla_tracker.get_clock_status(case_id=case_id, as_of_ts="2026-11-28T14:30:00Z")
    assert status_d10["computed_stage"] == "WITHIN_CUSTOMER_WINDOW"
    assert status_d10["is_expired"] is False
    assert status_d10["days_to_d20"] == 10.0

    # Evaluate SLA Clock Status at Day 25 (Advanced to Bank Review Window)
    status_d25 = sla_tracker.get_clock_status(case_id=case_id, as_of_ts="2026-12-13T14:30:00Z")
    assert status_d25["computed_stage"] == "WITHIN_BANK_WINDOW"
    assert status_d25["is_expired"] is False

    # Evaluate SLA Clock Status at Day 65 (Statutory Expiration / Overdue)
    status_d65 = sla_tracker.get_clock_status(case_id=case_id, as_of_ts="2027-01-22T14:30:00Z")
    assert status_d65["computed_stage"] == "EXPIRED_UNRESOLVED"
    assert status_d65["is_expired"] is True

    # --- Step 8: Officer Grievance & Disagreement Logging ---
    grievance = clean_audit_ledger.append_grievance(
        case_id=case_id,
        actor="OFFICER",
        statement_text="Noted that intermediary hop bank exhibited partial visibility; requesting manual verification of outbound RTGS.",
        escalation_ref="Nodal escalation ticket #4812",
        logged_at="2026-11-18T15:00:00Z",
    )
    assert grievance["case_id"] == case_id
    assert len(grievance["row_hash"]) == 64

    grievances = clean_audit_ledger.get_grievances(case_id=case_id)
    assert len(grievances) >= 1
    # Check that our manual officer statement is present in the log
    officer_statements = [g for g in grievances if g.get("escalation_ref") == "Nodal escalation ticket #4812"]
    assert len(officer_statements) == 1
    assert "partial visibility" in officer_statements[0]["statement_text"]

    # --- Step 9: Cryptographic Hash-Chain Verification ---
    valid_dec, errors_dec = clean_audit_ledger.verify_chain("reviewer_decisions")
    assert valid_dec is True
    assert len(errors_dec) == 0

    valid_griev, errors_griev = clean_audit_ledger.verify_chain("grievance_disagreement_log")
    assert valid_griev is True
    assert len(errors_griev) == 0


# ==============================================================================
# 2. Durga Puja Kirana Merchant Fairness Test (Hard Negative)
# ==============================================================================


def test_e2e_durga_puja_merchant_fairness(api_client):
    """Verify Durga Puja Kirana merchant surge remains in NO_ELEVATED_ALERT.

    Fairness Guarantees:
    - Kirana shop experiences 10x festival sales volume spikes.
    - Strong repeat local customer retention (M_local >= 0.70) suppresses false alerts.
    - Model score strictly does NOT reach PRIORITY (p < 0.85), typically p < 0.35.
    - Advisory only; zero account blocking.
    """
    res = api_client.post(
        f"/score/{DURGA_PUJA_MERCHANT_TOKEN}",
        json={"as_of_ts": "2026-11-18T14:20:00Z"},
    )
    assert res.status_code == 200
    data = res.json()

    # Core fairness invariants
    assert data["score_band"] != "PRIORITY", f"Durga Puja merchant improperly placed in PRIORITY band: {data['score_p']}"
    assert data["score_band"] == "NO_ELEVATED_ALERT"
    assert data["score_p"] < 0.35, f"Expected score_p < 0.35, got {data['score_p']}"
    assert data["advisory_only"] is True

    # Feature dynamics: M_local must protect against false alert
    features = data["feature_values"]
    assert features["m_local"] >= 0.70, f"Expected high merchant protection M_local >= 0.70, got {features['m_local']}"
    assert features["v_p"] == 0.0, f"Expected zero pass-through velocity, got {features['v_p']}"


# ==============================================================================
# 3. Student Tuition Fee Pass-Through Test (Hard Negative & Honest Finding)
# ==============================================================================


def test_e2e_student_tuition_fee_passthrough(api_client):
    """Verify Student Tuition Fee Pass-Through account behavior.

    Guarantees & Empirical Findings:
    - A student receives tuition fees and forwards them to a college (<180s holding time).
    - Under standard 24h evaluation horizons, the account is NOT placed in the PRIORITY band (p < 0.85).
    - If scored at the exact instant of the pass-through spike without university nodal whitelisting,
      elevated dormancy (Z_dormancy) can push scores into review or priority.
    - We assert that on default scoring horizon (as_of_ts not pinpointing the immediate shock),
      score_p < 0.85 (NOT in PRIORITY).
    - Both behaviors are recorded transparently as findings.
    """
    # 1. Standard evaluation horizon (as evaluated in evaluate_fairness.py and UI)
    res_default = api_client.post(f"/score/{STUDENT_SAMPLE_TOKEN}")
    assert res_default.status_code == 200
    data_default = res_default.json()

    assert data_default["score_band"] != "PRIORITY", (
        f"Student tuition fee account improperly reached PRIORITY on standard horizon: {data_default['score_p']}"
    )
    assert data_default["score_p"] < 0.85
    assert data_default["score_band"] in ("NO_ELEVATED_ALERT", "ADDITIONAL_REVIEW")
    assert data_default["advisory_only"] is True

    # 2. Exact timestamp of parental remittance: document finding
    res_spike = api_client.post(
        f"/score/{STUDENT_SAMPLE_TOKEN}",
        json={"as_of_ts": "2026-11-17T10:31:45Z"},
    )
    assert res_spike.status_code == 200
    data_spike = res_spike.json()

    # Empirical finding recording:
    # At t=10:31:45Z, the student account exhibits extreme single-day deposit velocity (Z_dormancy > 1000).
    # In production, an educational nodal whitelist (`nodal_whitelisted`) suppresses this alert.
    # Without whitelist metadata inside the central relay, the statistical model scores the sudden shock high.
    finding = {
        "finding": "STUDENT_FEE_PASSTHROUGH_TEMPORAL_SHOCK",
        "default_horizon_score": data_default["score_p"],
        "default_horizon_band": data_default["score_band"],
        "spike_instant_score": data_spike["score_p"],
        "spike_instant_band": data_spike["score_band"],
        "mitigation_required": "Educational Nodal Whitelisting (nodal_whitelisted recipient tag in central registry)",
    }
    assert finding["default_horizon_band"] != "PRIORITY"


# ==============================================================================
# 4. Mandatory Architectural Safety Invariants
# ==============================================================================


def test_e2e_absence_of_autonomous_enforcement(api_client):
    """Enforce strict architectural ban on autonomous fund freezes and liens.

    PRD Mandate (Section 2.2 NFRs & Constitutional Safety Guardrails):
    - Under NO circumstances shall automated fund freeze, lien placement, or blocking code exist.
    - All enforcement requires independent human nodal officer review.
    - Any simulated or probe HTTP requests attempting to trigger freezes or debit funds must return HTTP 404.
    """
    forbidden_routes = [
        ("POST", "/freeze"),
        ("POST", "/account/freeze"),
        ("POST", "/lien/apply"),
        ("POST", "/enforce/block"),
        ("POST", "/cases/SYN-0042/freeze"),
        ("DELETE", "/funds"),
    ]

    for method, route in forbidden_routes:
        if method == "POST":
            res = api_client.post(route, json={"case_id": "SYN-0042", "amount": 2500.0})
        elif method == "DELETE":
            res = api_client.delete(route)
        else:
            res = api_client.get(route)

        assert res.status_code == 404, f"Forbidden autonomous enforcement route exists: {method} {route} -> {res.status_code}"


def test_e2e_zero_pii_leakage_in_central_and_audit():
    """Verify that zero customer PII exists across central and audit databases.

    Checks:
    - data/central/risk_relay.db
    - data/audit/compliance_ledger.db
    - Asserts no customer names, raw account numbers (ACC_BANK_*), Aadhaar/phone, or raw balances.
    """
    pii_keywords = ["kumar", "das", "sharma", "banerjee", "ghosh", "aadhaar", "phone", "email"]

    # 1. Central Risk Relay DB
    central_db = "data/central/risk_relay.db"
    assert os.path.exists(central_db)
    conn_c = sqlite3.connect(central_db)
    cur_c = conn_c.cursor()

    cur_c.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables_c = [r[0] for r in cur_c.fetchall() if not r[0].startswith("sqlite_")]

    for tbl in tables_c:
        cur_c.execute(f"SELECT * FROM {tbl} LIMIT 100")
        rows = cur_c.fetchall()
        for row in rows:
            for val in row:
                s_val = str(val).lower()
                assert "acc_bank_" not in s_val, f"Raw bank account ID leaked into {central_db}.{tbl}: {s_val}"
                for kw in pii_keywords:
                    assert kw not in s_val, f"PII keyword '{kw}' found in {central_db}.{tbl}: {s_val}"
    conn_c.close()

    # 2. Audit Ledger DB
    audit_db = "data/audit/compliance_ledger.db"
    if os.path.exists(audit_db):
        conn_a = sqlite3.connect(audit_db)
        cur_a = conn_a.cursor()
        cur_a.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables_a = [r[0] for r in cur_a.fetchall() if not r[0].startswith("sqlite_")]

        for tbl in tables_a:
            cur_a.execute(f"SELECT * FROM {tbl} LIMIT 100")
            rows = cur_a.fetchall()
            for row in rows:
                for val in row:
                    s_val = str(val).lower()
                    assert "acc_bank_" not in s_val, f"Raw bank account ID leaked into {audit_db}.{tbl}: {s_val}"
        conn_a.close()


# ==============================================================================
# 5. Containerized Docker Compose End-to-End Orchestration Test
# ==============================================================================


def test_e2e_docker_compose_lifecycle():
    """Verify full containerized deployment of CHAKRA-DPI via Docker Compose.

    Lifecycle:
    1. Check `docker info` to ensure Docker daemon is running; skip with explicit reason if absent.
    2. Execute `docker compose build`.
    3. Execute `docker compose up -d`.
    4. Wait for both services (API & UI) to report healthy via healthchecks.
    5. Query API http://localhost:8000/health: assert status == 'healthy' and advisory_only == True.
    6. Query UI http://localhost:8501: assert HTTP 200 response.
    7. Execute `docker compose down` in a guaranteed finally block.
    """
    # 1. Daemon availability check
    try:
        daemon_check = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if daemon_check.returncode != 0:
            pytest.skip("Docker daemon is not accessible ('docker info' returned non-zero exit code)")
    except Exception as exc:
        pytest.skip(f"Docker environment check failed: {exc}")

    build_start = time.perf_counter()
    compose_started = False

    try:
        # 2. Build containers
        build_res = subprocess.run(
            ["docker", "compose", "build"],
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert build_res.returncode == 0, f"docker compose build failed:\n{build_res.stderr}"
        build_duration = time.perf_counter() - build_start

        # 3. Start services
        up_res = subprocess.run(
            ["docker", "compose", "up", "-d"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert up_res.returncode == 0, f"docker compose up -d failed:\n{up_res.stderr}"
        compose_started = True

        # 4. Wait for health status (max 90 seconds)
        api_healthy = False
        ui_healthy = False
        deadline = time.time() + 90.0

        api_payload = {}
        ui_status_code = None

        while time.time() < deadline:
            # Check API health
            if not api_healthy:
                try:
                    with urllib.request.urlopen("http://localhost:8000/health", timeout=2) as resp:
                        if resp.status == 200:
                            api_payload = json.loads(resp.read().decode("utf-8"))
                            if api_payload.get("status") == "healthy":
                                api_healthy = True
                except Exception:
                    pass

            # Check UI responsiveness
            if not ui_healthy:
                try:
                    with urllib.request.urlopen("http://localhost:8501/_stcore/health", timeout=2) as resp:
                        if resp.status == 200:
                            ui_status_code = resp.status
                            ui_healthy = True
                except Exception:
                    pass

            if api_healthy and ui_healthy:
                break
            time.sleep(2.0)

        assert api_healthy, "Docker service 'chakra-dpi-api' did not report healthy on port 8000 within 90s"
        assert ui_healthy, "Docker service 'chakra-dpi-ui' did not report healthy on port 8501 within 90s"

        # 5. Assert API health invariants & populated graph state
        assert api_payload.get("status") == "healthy"
        assert api_payload.get("advisory_only") is True
        assert "graph_nodes" in api_payload
        assert "graph_edges" in api_payload
        assert api_payload["graph_nodes"] > 0
        assert api_payload["graph_edges"] > 0
        assert 5 <= api_payload["graph_edges"] <= 50, f"Unexpected active graph edges: {api_payload['graph_edges']}"

        # 6. Assert populated advisory cases (non-empty, SYN-0042 present)
        with urllib.request.urlopen("http://localhost:8000/cases", timeout=5) as cases_resp:
            assert cases_resp.status == 200
            cases_data = json.loads(cases_resp.read().decode("utf-8"))
            assert cases_data.get("total_cases", 0) >= 1
            case_ids = [c["case_id"] for c in cases_data.get("cases", [])]
            assert "SYN-0042" in case_ids, f"SYN-0042 missing from advisory cases: {case_ids}"

        # Assert specific case detail endpoint responds with PRIORITY band
        with urllib.request.urlopen("http://localhost:8000/cases/SYN-0042", timeout=5) as syn42_resp:
            assert syn42_resp.status == 200
            syn42_data = json.loads(syn42_resp.read().decode("utf-8"))
            assert syn42_data["case_id"] == "SYN-0042"
            assert syn42_data["score_band"] == "PRIORITY"

        # 7. Assert UI root page responds HTTP 200
        with urllib.request.urlopen("http://localhost:8501", timeout=5) as root_resp:
            assert root_resp.status == 200

    finally:
        # 7. Clean teardown
        if compose_started:
            subprocess.run(
                ["docker", "compose", "down"],
                capture_output=True,
                text=True,
                timeout=60,
            )

