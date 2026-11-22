"""Phase 1 Full Integration Test Suite (Guide Day 10).

Verifies the complete end-to-end foundation built across Phase 1:
1. Synthetic Generation & Scenario Injection (generator.py, scenarios.py).
2. Bank-Local Privacy Vault & Feature Extraction (vault.py, local_features.py).
3. Mock HSM Tokenization Pipeline & 24h Dual-Key Overlap (hsm_mock.py).
4. Physical Storage Isolation & Strict Zero-PII Egress (risk_relay.db, compliance_ledger.db).
5. Temporal Graph Engine Ingestion & Feature Engineering (graph_engine.py).
6. Velocity Contrast & Ranking:
   - Konnagar scam mules have higher V_p than Durga Puja kirana merchants.
   - Student fee pass-through accounts are NOT ranked above mules by raw V_p alone.
"""

import math
import os
import re
import sqlite3
import pytest
from datetime import datetime, timezone, timedelta

from src.init_dbs import init_all
from src.simulator.scenarios import run_scenario_pipeline
from src.bank_local.vault import BankVault
from src.bank_local.local_features import LocalFeaturePayload, calculate_local_metrics
from src.token_service.hsm_mock import MockHSMService, PseudonymousEdgePipeline, RevokedEpochError
from src.risk_service.graph_engine import TemporalGraphEngine


@pytest.fixture(scope="module")
def phase1_env(tmp_path_factory):
    """Set up an end-to-end Phase 1 integration test environment in a temporary directory."""
    temp_dir = tmp_path_factory.mktemp("phase1_integration")
    base_data = str(temp_dir)

    # 1. Initialize all 4 isolated SQLite databases
    init_all(base_data_dir=base_data, reset=True)

    # 2. Run scenario pipeline (300 accounts for fast deterministic execution)
    all_txns, account_labels, scenario_metrics = run_scenario_pipeline(
        config_path="configs/simulation_v1.yaml",
        accounts_override=300,
        full=False,
        data_dir=base_data,
        seed=42
    )

    # 3. Initialize Mock HSM and process tokenization pipeline
    kms_db = os.path.join(base_data, "kms", "hsm_mock.db")
    hsm = MockHSMService(kms_db_path=kms_db)
    risk_db = os.path.join(base_data, "central", "risk_relay.db")
    pipeline = PseudonymousEdgePipeline(
        hsm_service=hsm,
        central_db_path=risk_db,
        base_data_dir=base_data,
        min_threshold_inr=1000.0
    )
    ingested_edges = pipeline.process_edges(stream_mode=True)

    # Build account to token mapping from bank vaults
    acc_to_token = {}
    for bank_id in ["BANK_A", "BANK_B", "BANK_C", "BANK_D", "BANK_E"]:
        bank_db = os.path.join(base_data, "banks", f"{bank_id.lower()}.db")
        if os.path.exists(bank_db):
            conn = sqlite3.connect(bank_db)
            for row in conn.execute("SELECT account_id, token_hash FROM local_token_map").fetchall():
                acc_to_token[row[0]] = row[1]
            conn.close()

    return {
        "base_data": base_data,
        "all_txns": all_txns,
        "account_labels": account_labels,
        "scenario_metrics": scenario_metrics,
        "ingested_edges": ingested_edges,
        "acc_to_token": acc_to_token,
        "hsm": hsm,
        "risk_db": risk_db,
        "kms_db": kms_db,
        "compliance_db": os.path.join(base_data, "audit", "compliance_ledger.db")
    }


def test_end_to_end_zero_pii_across_non_bank_stores(phase1_env):
    """Verify that zero PII exists anywhere in Central, KMS, or Audit stores."""
    non_bank_dbs = [
        phase1_env["risk_db"],
        phase1_env["kms_db"],
        phase1_env["compliance_db"]
    ]

    # Prohibited identifier patterns
    account_id_pattern = re.compile(r"ACC_BANK_[A-E]_\d+", re.IGNORECASE)
    pii_keywords = {"account_id", "synthetic_name", "balance_inr", "mu_90d", "sigma_90d"}

    for db_path in non_bank_dbs:
        assert os.path.exists(db_path), f"Database must exist: {db_path}"
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        # 1. Schema check: verify column names
        tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';").fetchall()
        for (tbl,) in tables:
            columns = [col[1].lower() for col in cur.execute(f"PRAGMA table_info({tbl});").fetchall()]
            for pii_col in pii_keywords:
                assert pii_col not in columns, (
                    f"Privacy violation: Prohibited column '{pii_col}' found in non-bank table '{tbl}' in {db_path}"
                )

            # 2. Content deep scan: check every text cell
            rows = cur.execute(f"SELECT * FROM {tbl};").fetchall()
            for r in rows:
                for val in r:
                    if isinstance(val, str):
                        # Ensure no raw bank account identifiers leaked
                        match = account_id_pattern.search(val)
                        assert not match, (
                            f"Privacy violation: Raw account ID '{match.group(0)}' leaked into table '{tbl}' in {db_path}"
                        )
        conn.close()


def test_hsm_key_rotation_and_overlap_lifecycle(phase1_env):
    """Verify HSM key rotation, sliding 24-hour dual-key overlap, and emergency revocation."""
    hsm = phase1_env["hsm"]
    now = datetime.now(timezone.utc)

    # 1. Create initial active epoch
    epoch_v1 = hsm.create_epoch(
        epoch_id="EPOCH-INT-TEST-01",
        valid_from=now - timedelta(hours=1),
        duration_hours=24,
        overlap_hours=24
    )
    assert epoch_v1 == "EPOCH-INT-TEST-01"

    # Tokenize with epoch_v1
    tok1 = hsm.tokenize("ACC_BANK_A_000001", epoch_id=epoch_v1, requesting_bank_id="BANK_A", as_of_ts=now)
    assert len(tok1) == 64

    # 2. Rotate to epoch_v2: epoch_v1 must enter overlap window
    epoch_v2 = hsm.rotate(new_epoch_id="EPOCH-INT-TEST-02", requesting_bank_id="SYSTEM")
    assert epoch_v2 == "EPOCH-INT-TEST-02"

    # Verify that epoch_v1 is still usable for token resolution during overlap
    tok1_overlap = hsm.tokenize("ACC_BANK_A_000001", epoch_id=epoch_v1, requesting_bank_id="BANK_A", as_of_ts=now)
    assert tok1_overlap == tok1

    # 3. Emergency revocation of epoch_v1
    hsm.revoke(epoch_id=epoch_v1, requesting_bank_id="SYSTEM")

    # Revoked epoch must fail closed immediately
    with pytest.raises(RevokedEpochError):
        hsm.tokenize("ACC_BANK_A_000001", epoch_id=epoch_v1, requesting_bank_id="BANK_A", as_of_ts=now)


def test_bank_local_feature_extractor_payload_validation(phase1_env):
    """Verify BankVault local feature extraction and strict Pydantic payload enforcement."""
    base_data = phase1_env["base_data"]
    vault = BankVault(bank_id="BANK_A", data_dir=os.path.join(base_data, "banks"))

    # Pick an account from Bank A
    acc_id = "ACC_BANK_A_000001"
    account = vault.get_account(acc_id)
    assert account is not None, "Expected test account ACC_BANK_A_000001 to exist"

    z_dorm, m_local, cold_start = calculate_local_metrics(
        vault=vault,
        account_id=acc_id,
        as_of_ts="2026-11-22T00:00:00Z"
    )

    # Construct compliant LocalFeaturePayload
    payload = LocalFeaturePayload(
        token_hash="a" * 64,
        z_dormancy=z_dorm,
        m_local=m_local,
        cold_start=cold_start,
        source_bank_id="BANK_A"
    )
    assert payload.source_bank_id == "BANK_A"
    assert 0.0 <= payload.m_local <= 1.0

    # Ensure payload rejects extra fields (fail-closed policy)
    with pytest.raises(ValueError):
        LocalFeaturePayload(
            token_hash="a" * 64,
            z_dormancy=z_dorm,
            m_local=m_local,
            cold_start=cold_start,
            source_bank_id="BANK_A",
            account_id=acc_id  # Unauthorized field
        )


def test_temporal_graph_velocity_ranking(phase1_env):
    """Verify temporal graph pass-through velocity rankings:

    1. Konnagar scam mules have higher V_p than Durga Puja merchants (V_p_mule > V_p_merchant).
    2. Durga Puja merchants have zero rapid sweep-out velocity (V_p = 0.0).
    3. Student fee pass-through accounts are NOT ranked above mules by raw V_p alone (V_p_student <= V_p_mule).
    """
    account_labels = phase1_env["account_labels"]
    acc_to_token = phase1_env["acc_to_token"]
    risk_db = phase1_env["risk_db"]

    # Identify accounts
    konnagar_mule_accs = [
        aid for aid, l in account_labels.items()
        if "konnagar_scam_mule" in l.scenario_label and l.is_mule == 1
    ]
    puja_merchant_accs = [
        aid for aid, l in account_labels.items()
        if "durga_puja_surge_merchant" in l.scenario_label and l.is_mule == 0
    ]
    student_accs = [
        aid for aid, l in account_labels.items()
        if "student_fee_passthrough" in l.scenario_label and l.is_mule == 0
    ]

    assert len(konnagar_mule_accs) > 0, "Konnagar mules must be present in simulation"
    assert len(puja_merchant_accs) > 0, "Durga Puja merchants must be present in simulation"
    assert len(student_accs) > 0, "Student accounts must be present in simulation"

    # Evaluate temporal graph at Konnagar scam execution window:
    # Konnagar scam occurs on 2026-11-18 between 14:15:00Z and 14:18:49Z
    scam_window_engine = TemporalGraphEngine(rolling_window_sec=3600)
    scam_window_engine.replay_from_db(db_path=risk_db, end_ts="2026-11-18T14:25:00Z")

    mule_velocities = []
    for aid in konnagar_mule_accs:
        tok = acc_to_token.get(aid)
        if tok and scam_window_engine.graph.has_node(tok):
            feat = scam_window_engine.compute_node_features(tok)
            # Only consider mule nodes that have both inflow and outflow (layering hops)
            if feat.in_degree > 0 and feat.out_degree > 0:
                mule_velocities.append(feat.v_p)

    assert len(mule_velocities) > 0, "Expected active Konnagar mule layering nodes"
    max_mule_vp = max(mule_velocities)

    # Merchants at Puja surge window:
    # Durga Puja surge occurs on 2026-11-19 & 2026-11-20
    puja_window_engine = TemporalGraphEngine(rolling_window_sec=3600)
    puja_window_engine.replay_from_db(db_path=risk_db, end_ts="2026-11-20T12:00:00Z")

    merchant_velocities = []
    for aid in puja_merchant_accs:
        tok = acc_to_token.get(aid)
        if tok and puja_window_engine.graph.has_node(tok):
            feat = puja_window_engine.compute_node_features(tok)
            merchant_velocities.append(feat.v_p)

    # 1. Konnagar mules must have higher V_p than Durga Puja merchants
    # In fact, legitimate merchants have zero onward sweep-out in the window -> V_p == 0.0
    for vp_m in merchant_velocities:
        assert vp_m == 0.0, f"Durga Puja merchants must have V_p = 0.0 (got {vp_m})"
        assert max_mule_vp > vp_m, f"Mule V_p ({max_mule_vp}) must exceed merchant V_p ({vp_m})"

    # 2. Student fee pass-through accounts:
    # Find active student transactions in risk_relay.db
    conn_risk = sqlite3.connect(risk_db)
    student_velocities = []

    for aid in student_accs:
        tok = acc_to_token.get(aid)
        if not tok:
            continue
        # Find the timestamp of the student's tuition outflow
        out_row = conn_risk.execute(
            "SELECT event_ts FROM pseudonymous_edges WHERE src_token = ? ORDER BY event_ts ASC LIMIT 1",
            (tok,)
        ).fetchone()

        if out_row:
            disburse_ts = out_row[0]
            # Advance replay up to 10 minutes past disbursement
            dt_eval = datetime.fromisoformat(disburse_ts.replace("Z", "+00:00")) + timedelta(minutes=10)
            eval_engine = TemporalGraphEngine(rolling_window_sec=3600)
            eval_engine.replay_from_db(db_path=risk_db, end_ts=dt_eval.isoformat())

            if eval_engine.graph.has_node(tok):
                feat = eval_engine.compute_node_features(tok)
                if feat.in_degree > 0 and feat.out_degree > 0:
                    student_velocities.append(feat.v_p)

    conn_risk.close()

    assert len(student_velocities) > 0, "Expected active student pass-through nodes"
    max_student_vp = max(student_velocities)

    # Assert student accounts are NOT ranked above mules by raw V_p alone
    assert max_student_vp <= max_mule_vp, (
        f"Critical ranking assertion: Student pass-through V_p ({max_student_vp:.4f}) must not rank "
        f"above Konnagar scam mule V_p ({max_mule_vp:.4f})."
    )

    # Finding for Phase 09 Modeling:
    # Note: Although max_student_vp <= max_mule_vp (0.4860 <= 0.7635), student V_p is non-zero,
    # demonstrating that raw pass-through velocity alone cannot cleanly isolate benign students without
    # the multi-feature classifier (which combines Z_dormancy, M_local, and counterparty whitelisting).
    print(f"\n[Phase 1 Integration Finding] Max Mule V_p: {max_mule_vp:.4f} | Max Student V_p: {max_student_vp:.4f} | Merchant V_p: 0.0000")
