"""Unit and integration tests for cryptographic audit ledger (Guide Day 18 / Step 1).

Tests:
1. Genesis hash ("0"*64) on table initialization.
2. Hash chaining: SHA256(prev_hash || canonical_payload_json).
3. Canonical JSON determinism (key sorting, compact whitespace, UTF-8).
4. SQLite triggers preventing UPDATE and DELETE at the engine level.
5. Full chain verification (verify_chain) on untampered audit records.
6. Tamper evidence: detecting modified payload or broken hash link.
7. Validation guards for decision types and actors.
8. SLA transition and notice issuance ledger logging helpers.
"""

import hashlib
import json
import sqlite3
import pytest

from src.compliance.audit_ledger import (
    GENESIS_HASH,
    AuditLedger,
    canonical_json,
    compute_row_hash,
)
from src.init_dbs import init_compliance_db


@pytest.fixture
def temp_ledger(tmp_path):
    """Create a temporary compliance ledger database for testing."""
    db_path = str(tmp_path / "compliance_ledger.db")
    init_compliance_db(db_path)
    return AuditLedger(db_path=db_path)


def test_genesis_hash_and_hash_chaining(temp_ledger):
    """Verify first row uses genesis hash and subsequent rows chain cryptographically."""
    # Insert first decision
    dec1 = temp_ledger.append_decision(
        case_id="CASE-001",
        reviewer_id="OFFICER_01",
        decision_type="REFER_BANK_LEA",
        officer_reasoning="Suspicious mule pass-through activity detected.",
        decided_at="2026-11-22T10:00:00Z",
    )
    assert dec1["prev_hash"] == GENESIS_HASH
    assert len(dec1["row_hash"]) == 64

    # Verify expected hash
    payload1 = {
        "case_id": "CASE-001",
        "decided_at": "2026-11-22T10:00:00Z",
        "decision_type": "REFER_BANK_LEA",
        "officer_reasoning": "Suspicious mule pass-through activity detected.",
        "reviewer_id": "OFFICER_01",
    }
    expected_hash1 = hashlib.sha256((GENESIS_HASH + canonical_json(payload1)).encode("utf-8")).hexdigest()
    assert dec1["row_hash"] == expected_hash1

    # Insert second decision
    dec2 = temp_ledger.append_decision(
        case_id="CASE-002",
        reviewer_id="OFFICER_02",
        decision_type="REQUEST_CUSTOMER_EXPLANATION",
        officer_reasoning="Festival surge detected; issuing 20-day explanation request.",
        decided_at="2026-11-22T10:05:00Z",
    )
    assert dec2["prev_hash"] == dec1["row_hash"]

    # Insert third decision
    dec3 = temp_ledger.append_decision(
        case_id="CASE-003",
        reviewer_id="OFFICER_01",
        decision_type="NO_ACTION",
        officer_reasoning="Legitimate Durga Puja decorator account; low velocity.",
        decided_at="2026-11-22T10:10:00Z",
    )
    assert dec3["prev_hash"] == dec2["row_hash"]

    # Verify complete chain
    is_valid, errors = temp_ledger.verify_chain("reviewer_decisions")
    assert is_valid is True
    assert len(errors) == 0


def test_canonical_json_determinism():
    """Verify canonical JSON sorts keys and eliminates extra whitespace."""
    dict_a = {"z": 1, "a": "hello", "m": [1, 2, 3]}
    dict_b = {"a": "hello", "m": [1, 2, 3], "z": 1}

    # Must produce bitwise identical strings
    str_a = canonical_json(dict_a)
    str_b = canonical_json(dict_b)
    assert str_a == str_b
    assert str_a == '{"a":"hello","m":[1,2,3],"z":1}'

    # Check non-ascii unicode preservation (Bengali / Hindi)
    bengali_dict = {"text": "দুর্গাপূজা সমিতি", "amount": 5000}
    bengali_str = canonical_json(bengali_dict)
    assert "দুর্গাপূজা সমিতি" in bengali_str
    assert "\\u" not in bengali_str


def test_sqlite_triggers_prevent_update_and_delete(temp_ledger):
    """Verify that SQLite engine triggers raise IntegrityError/OperationalError on UPDATE or DELETE."""
    temp_ledger.append_decision(
        case_id="CASE-TRIG-01",
        reviewer_id="OFFICER_TEST",
        decision_type="NO_ACTION",
        officer_reasoning="Normal transaction behavior.",
        decided_at="2026-11-22T11:00:00Z",
    )

    conn = sqlite3.connect(temp_ledger.db_path)
    cur = conn.cursor()

    # Attempt direct UPDATE
    with pytest.raises((sqlite3.IntegrityError, sqlite3.OperationalError), match="Audit ledger is append-only: UPDATE prohibited"):
        cur.execute("UPDATE reviewer_decisions SET officer_reasoning='Tampered reason';")

    # Attempt direct DELETE
    with pytest.raises((sqlite3.IntegrityError, sqlite3.OperationalError), match="Audit ledger is append-only: DELETE prohibited"):
        cur.execute("DELETE FROM reviewer_decisions;")

    conn.close()


def test_sqlite_triggers_on_grievance_log(temp_ledger):
    """Verify triggers prevent UPDATE or DELETE on grievance_disagreement_log."""
    temp_ledger.append_grievance(
        case_id="CASE-GRIEV-01",
        actor="CUSTOMER",
        statement_text="This account belongs to an educational institution.",
        escalation_ref="ESC-101",
        logged_at="2026-11-22T11:15:00Z",
    )

    conn = sqlite3.connect(temp_ledger.db_path)
    cur = conn.cursor()

    with pytest.raises((sqlite3.IntegrityError, sqlite3.OperationalError), match="Audit ledger is append-only: UPDATE prohibited"):
        cur.execute("UPDATE grievance_disagreement_log SET statement_text='Tampered grievance';")

    with pytest.raises((sqlite3.IntegrityError, sqlite3.OperationalError), match="Audit ledger is append-only: DELETE prohibited"):
        cur.execute("DELETE FROM grievance_disagreement_log;")

    conn.close()


def test_tamper_evidence_detection(temp_ledger):
    """Verify that verify_chain detects retroactive tampering if triggers are dropped."""
    temp_ledger.append_decision(
        case_id="CASE-A",
        reviewer_id="OFFICER_1",
        decision_type="REFER_BANK_LEA",
        officer_reasoning="Original reasoning A",
        decided_at="2026-11-22T08:00:00Z",
    )
    temp_ledger.append_decision(
        case_id="CASE-B",
        reviewer_id="OFFICER_2",
        decision_type="NO_ACTION",
        officer_reasoning="Original reasoning B",
        decided_at="2026-11-22T08:30:00Z",
    )

    # Initial chain is valid
    is_valid, errors = temp_ledger.verify_chain("reviewer_decisions")
    assert is_valid is True
    assert len(errors) == 0

    # Simulate an attacker dropping triggers and modifying row 0
    conn = sqlite3.connect(temp_ledger.db_path)
    conn.execute("DROP TRIGGER abort_reviewer_decisions_update;")
    conn.execute("UPDATE reviewer_decisions SET officer_reasoning='Altered reasoning!' WHERE case_id='CASE-A';")
    conn.commit()
    conn.close()

    # verify_chain must detect the modification
    is_valid, errors = temp_ledger.verify_chain("reviewer_decisions")
    assert is_valid is False
    assert len(errors) > 0
    assert any("hash mismatch" in err or "link broken" in err for err in errors)


def test_invalid_decision_and_actor_inputs(temp_ledger):
    """Verify input validation rejects unauthorized decision types and actors."""
    with pytest.raises(ValueError, match="Invalid decision_type"):
        temp_ledger.append_decision(
            case_id="CASE-BAD",
            reviewer_id="OFFICER_1",
            decision_type="FREEZE_IMMEDIATELY",  # Illegal automated freeze
            officer_reasoning="Trying to freeze account",
        )

    with pytest.raises(ValueError, match="Invalid actor"):
        temp_ledger.append_grievance(
            case_id="CASE-BAD",
            actor="SYSTEM_BOT",  # Illegal actor
            statement_text="Automated dispute",
        )


def test_sla_and_notice_helpers(temp_ledger):
    """Verify SLA transition and notice generation logging helpers write to hash-chained log."""
    temp_ledger.append_sla_transition(
        case_id="CASE-SLA-01",
        new_status="WITHIN_CUSTOMER_WINDOW",
        actor="OFFICER",
        reason="Initial notice served to customer",
        escalation_ref="CLOCK-001",
    )

    temp_ledger.append_notice_log(
        case_id="CASE-SLA-01",
        notice_id="NOTIF-EN-001",
        language="EN",
        template_version="v1.0.0",
    )

    # Verify entries in grievance_disagreement_log
    entries = temp_ledger.get_grievances(case_id="CASE-SLA-01")
    assert len(entries) == 2
    assert "SLA_TRANSITION" in entries[0]["statement_text"]
    assert "NOTICE_ISSUED" in entries[1]["statement_text"]

    # Verify hash chain validity
    is_valid, errors = temp_ledger.verify_chain("grievance_disagreement_log")
    assert is_valid is True
    assert len(errors) == 0
