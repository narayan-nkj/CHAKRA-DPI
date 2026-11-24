"""Test suite for Phase 09: FastAPI Central Risk Service.

Verifies:
1. Health & version endpoints with mandatory advisory_only flags and statutory disclaimers.
2. Ingestion of pseudonymous edges into in-memory multigraph and central DB.
3. Strict fail-closed rejection (HTTP 422/400) of payloads containing raw bank PII (account_id, etc.).
4. Konnagar scam mule token scores in PRIORITY band and yields case_id SYN-0042.
5. Durga Puja merchant token does NOT score in PRIORITY band (fairness guarantee).
6. Institution coverage ratio (e.g. 2 of 5, 3 of 5) and stale feed flag calculations.
7. Advisory case persistence and retrieval via GET /cases and GET /cases/{case_id}.
8. Total absence of autonomous freeze/lien/debit routes (HTTP 404).
"""

import os
import re
import sqlite3
import pytest
from fastapi.testclient import TestClient

from src.risk_service.api import STATUTORY_DISCLAIMER, app

# Deterministic simulation demo tokens under seed=42 (ACC_BANK_C_002001 and ACC_BANK_A_000007)
KONNAGAR_MULE_TOKEN = "fd3e89a0c32e407b3851990535a9afd73732be0b1c959cbf072275edf161d6dc"
DURGA_PUJA_MERCHANT_TOKEN = "9a861e6fb42f5f583ff046e456b5330f4c997c6dd24302ae20c8c4906f6b11b6"


@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient fixture with lifespan management."""
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_version_endpoints(client):
    """Verify health and version endpoints comply with schema and advisory invariant."""
    # Health
    res_h = client.get("/health")
    assert res_h.status_code == 200
    data_h = res_h.json()
    assert data_h["status"] == "healthy"
    assert data_h["service"] == "chakra-risk-relay"
    assert data_h["advisory_only"] is True
    assert "All enforcement requires independent human nodal officer review under RBI Annex III procedures (reference - needs legal review)." in data_h["disclaimer"]
    assert isinstance(data_h["graph_nodes"], int)
    assert isinstance(data_h["graph_edges"], int)

    # Version
    res_v = client.get("/version")
    assert res_v.status_code == 200
    data_v = res_v.json()
    assert data_v["api_version"] == "1.0.0"
    assert data_v["model_version"] == "1.0.0"
    assert data_v["feature_version"] == "1.0"
    assert data_v["advisory_only"] is True
    assert "All enforcement requires independent human nodal officer review under RBI Annex III procedures (reference - needs legal review)." in data_v["disclaimer"]


def test_ingest_edges_valid_batch(client):
    """Verify batch ingestion of pseudonymous edges."""
    edge_payload = [
        {
            "edge_id": "EDGE-TEST-VALID-01",
            "src_token": "a" * 64,
            "dst_token": "b" * 64,
            "log_amount": 7.60,
            "amount_inr": 2000.0,
            "delta_t_sec": 30.0,
            "channel_id": "UPI",
            "source_bank_id": "BANK_A",
            "epoch_id": "EPOCH-2026-11-20",
            "event_ts": "2026-11-20T12:00:00Z",
        },
        {
            "edge_id": "EDGE-TEST-VALID-02",
            "src_token": "b" * 64,
            "dst_token": "c" * 64,
            "log_amount": 8.00,
            "amount_inr": 3000.0,
            "delta_t_sec": 45.0,
            "channel_id": "IMPS",
            "source_bank_id": "BANK_B",
            "epoch_id": "EPOCH-2026-11-20",
            "event_ts": "2026-11-20T12:01:00Z",
        },
    ]

    try:
        res = client.post("/ingest/edges", json=edge_payload)
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "success"
        assert data["ingested_count"] == 2
        assert data["advisory_only"] is True
        assert data["disclaimer"] == STATUTORY_DISCLAIMER
    finally:
        from src.risk_service.api import service_manager
        if os.path.exists(service_manager.db_path):
            conn = sqlite3.connect(service_manager.db_path)
            conn.execute("DELETE FROM pseudonymous_edges WHERE edge_id LIKE 'EDGE-TEST%';")
            conn.commit()
            conn.close()


def test_ingest_edges_rejects_raw_pii_keywords(client):
    """Verify strict fail-closed rejection of payloads with prohibited bank PII."""
    prohibited_fields = ["account_id", "synthetic_name", "balance_inr", "customer_name"]

    for field in prohibited_fields:
        dirty_edge = {
            "edge_id": f"EDGE-DIRTY-{field.upper()}",
            "src_token": "a" * 64,
            "dst_token": "b" * 64,
            "log_amount": 7.60,
            "source_bank_id": "BANK_A",
            "epoch_id": "EPOCH-01",
            "event_ts": "2026-11-20T12:00:00Z",
            field: "ACC_BANK_A_000042",
        }
        res = client.post("/ingest/edges", json=[dirty_edge])
        assert res.status_code == 422
        data = res.json()
        assert "PRIVACY BOUNDARY VIOLATION" in data["detail"]
        assert data["advisory_only"] is True


def test_ingest_edges_rejects_raw_account_pattern(client):
    """Verify that edge_id or other strings containing raw account ID patterns are rejected."""
    leaky_edge = {
        "edge_id": "EDGE-ACC_BANK_A_000042-TRANSFER",
        "src_token": "a" * 64,
        "dst_token": "b" * 64,
        "log_amount": 7.60,
        "source_bank_id": "BANK_A",
        "epoch_id": "EPOCH-01",
        "event_ts": "2026-11-20T12:00:00Z",
    }
    res = client.post("/ingest/edges", json=[leaky_edge])
    assert res.status_code == 422
    data = res.json()
    assert "PRIVACY BOUNDARY VIOLATION" in data["detail"] or "raw account identifier" in data["detail"].lower()


def test_konnagar_mule_scores_priority_and_case_syn0042(client):
    """Verify that Konnagar scam mule token scores in the PRIORITY band and yields case_id SYN-0042."""
    res = client.post(
        f"/score/{KONNAGAR_MULE_TOKEN}",
        json={"as_of_ts": "2026-11-18T14:20:00Z"},
    )
    assert res.status_code == 200
    data = res.json()

    # Core Requirements:
    assert data["case_id"] == "SYN-0042"
    assert data["score_band"] == "PRIORITY"
    assert data["score_p"] >= 0.85
    assert data["advisory_only"] is True
    assert data["disclaimer"] == STATUTORY_DISCLAIMER

    # Features and Explanations
    assert "v_p" in data["feature_values"]
    assert "z_dormancy" in data["feature_values"]
    assert data["feature_values"]["v_p"] > 0.50
    assert data["feature_values"]["z_dormancy"] > 500.0

    # Signed contributions
    assert "v_p" in data["feature_contributions"]
    assert "z_dormancy" in data["feature_contributions"]
    assert data["intercept"] is not None

    # Provenance
    assert "coverage_ratio" in data
    assert data["total_banks_count"] == 5
    assert data["participating_banks_count"] >= 1
    assert data["partial_visibility_warning"] is not None


def test_durga_puja_merchant_does_not_score_priority(client):
    """Verify that Durga Puja Kirana merchant token does NOT score in the PRIORITY band."""
    res = client.post(f"/score/{DURGA_PUJA_MERCHANT_TOKEN}")
    assert res.status_code == 200
    data = res.json()

    assert data["score_band"] != "PRIORITY"
    assert data["score_band"] in ("NO_ELEVATED_ALERT", "ADDITIONAL_REVIEW")
    assert data["score_p"] < 0.35
    assert data["advisory_only"] is True


def test_provenance_coverage_ratio_and_stale_flag(client):
    """Verify institution coverage ratio, blind spot warning, and feed freshness."""
    res = client.post(
        f"/score/{KONNAGAR_MULE_TOKEN}",
        json={"as_of_ts": "2026-11-18T14:20:00Z"},
    )
    assert res.status_code == 200
    data = res.json()

    assert re.match(r"\d+ of \d+", data["coverage_ratio"])
    assert data["participating_banks_count"] <= data["total_banks_count"]
    assert data["stale_feed_flag"] in (0, 1)
    assert isinstance(data["feed_freshness"], dict)
    assert "BANK_A" in data["feed_freshness"]


def test_cases_persistence_and_retrieval(client):
    """Verify that scoring creates cases in advisory_cases, retrievable via GET /cases and GET /cases/{id}."""
    # List cases
    res_list = client.get("/cases")
    assert res_list.status_code == 200
    data_list = res_list.json()
    assert data_list["total_cases"] >= 1
    assert len(data_list["cases"]) >= 1

    # Get specific case
    res_case = client.get("/cases/SYN-0042")
    assert res_case.status_code == 200
    case_data = res_case.json()
    assert case_data["case_id"] == "SYN-0042"
    assert case_data["score_band"] == "PRIORITY"
    assert case_data["advisory_only"] is True

    # Alias retrieval (CASE-SYN-0042)
    res_alias = client.get("/cases/CASE-SYN-0042")
    assert res_alias.status_code == 200
    assert res_alias.json()["case_id"] == "SYN-0042"

    # Non-existent case
    res_404 = client.get("/cases/SYN-999999")
    assert res_404.status_code == 404
    assert res_404.json()["advisory_only"] is True


def test_absence_of_autonomous_freeze_or_lien_routes(client):
    """Statutory Constitutional Safety: Verify no freeze, lien, or debit routes exist."""
    prohibited_endpoints = [
        "/freeze/ACC_BANK_A_000001",
        "/lien/ACC_BANK_A_000001",
        "/block/ACC_BANK_A_000001",
        "/debit/ACC_BANK_A_000001",
        "/hold/ACC_BANK_A_000001",
        "/restrict/ACC_BANK_A_000001",
    ]

    for endpoint in prohibited_endpoints:
        res_post = client.post(endpoint)
        assert res_post.status_code == 404, f"Prohibited action endpoint '{endpoint}' must return 404"
        assert res_post.json()["advisory_only"] is True

        res_get = client.get(endpoint)
        assert res_get.status_code == 404, f"Prohibited action endpoint '{endpoint}' must return 404"
        assert res_get.json()["advisory_only"] is True
