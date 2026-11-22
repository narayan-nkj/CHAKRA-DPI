"""Unit tests for RBI Annex III Statutory SLA Tracker (Guide Day 17 / Step 2).

Tests:
1. Cumulative default timeline math (t0+20d, t0+30d, t0+60d).
2. Configurable custom timeline durations and ordering validation.
3. Dynamic stage computation as time progresses.
4. Statutory expiration detection at 60 days.
5. Status transition recording with dual updates: SQLite and AuditLedger.
6. Cryptographic hash chain validity across SLA lifecycle transitions.
"""

from datetime import datetime, timedelta, timezone
import pytest

from src.compliance.audit_ledger import AuditLedger
from src.compliance.sla_tracker import (
    SLATracker,
    STATUS_EXPIRED_UNRESOLVED,
    STATUS_RESOLVED_NO_ACTION,
    STATUS_WITHIN_BANK_WINDOW,
    STATUS_WITHIN_CUSTOMER_WINDOW,
    STATUS_WITHIN_LEA_WINDOW,
)
from src.init_dbs import init_compliance_db


@pytest.fixture
def temp_tracker(tmp_path):
    """Create a temporary SLA tracker connected to an isolated test compliance database."""
    db_path = str(tmp_path / "compliance_ledger.db")
    init_compliance_db(db_path)
    ledger = AuditLedger(db_path=db_path)
    tracker = SLATracker(db_path=db_path, ledger=ledger)
    return tracker, ledger


def test_default_cumulative_sla_math(temp_tracker):
    """Verify default cumulative schedule: t0+20, t0+30, t0+60."""
    tracker, ledger = temp_tracker
    t0 = "2026-11-01T00:00:00+00:00"

    clock = tracker.create_sla_clock(case_id="CASE-KOL-001", t0_ts=t0)
    assert clock["case_id"] == "CASE-KOL-001"
    assert clock["t0_advisory_ts"] == t0
    assert clock["d20_explanation_due"] == "2026-11-21T00:00:00+00:00"  # +20 days
    assert clock["d30_bank_decision_due"] == "2026-12-01T00:00:00+00:00"  # +30 days
    assert clock["d60_lea_hard_cap"] == "2026-12-31T00:00:00+00:00"  # +60 days
    assert clock["current_status"] == STATUS_WITHIN_CUSTOMER_WINDOW


def test_configurable_sla_durations(tmp_path):
    """Verify custom SLA duration configuration."""
    db_path = str(tmp_path / "custom_compliance.db")
    init_compliance_db(db_path)

    custom_tracker = SLATracker(
        db_path=db_path,
        customer_days=10,
        bank_days=25,
        lea_days=45,
    )
    t0 = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    clock = custom_tracker.create_sla_clock(case_id="CASE-CUSTOM", t0_ts=t0)

    assert clock["d20_explanation_due"] == "2026-11-11T12:00:00+00:00"
    assert clock["d30_bank_decision_due"] == "2026-11-26T12:00:00+00:00"
    assert clock["d60_lea_hard_cap"] == "2026-12-16T12:00:00+00:00"

    # Reject non-increasing intervals
    with pytest.raises(ValueError, match="strictly increasing"):
        SLATracker(db_path=db_path, customer_days=30, bank_days=20, lea_days=60)


def test_dynamic_status_computation(temp_tracker):
    """Verify status stages across elapsed time windows."""
    tracker, _ = temp_tracker
    t0_dt = datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)
    tracker.create_sla_clock(case_id="CASE-DYN", t0_ts=t0_dt)

    # 1. Day 5: Customer Window
    st_day5 = tracker.get_clock_status("CASE-DYN", as_of_ts=t0_dt + timedelta(days=5))
    assert st_day5["computed_stage"] == STATUS_WITHIN_CUSTOMER_WINDOW
    assert st_day5["days_elapsed"] == 5.0
    assert st_day5["days_to_d20"] == 15.0
    assert not st_day5["is_expired"]

    # 2. Day 22: Bank Review Window
    st_day22 = tracker.get_clock_status("CASE-DYN", as_of_ts=t0_dt + timedelta(days=22))
    assert st_day22["computed_stage"] == STATUS_WITHIN_BANK_WINDOW
    assert st_day22["days_to_d30"] == 8.0
    assert not st_day22["is_expired"]

    # 3. Day 40: LEA Window
    st_day40 = tracker.get_clock_status("CASE-DYN", as_of_ts=t0_dt + timedelta(days=40))
    assert st_day40["computed_stage"] == STATUS_WITHIN_LEA_WINDOW
    assert st_day40["days_to_d60"] == 20.0
    assert not st_day40["is_expired"]

    # 4. Day 61: Statutory Expired
    st_day61 = tracker.get_clock_status("CASE-DYN", as_of_ts=t0_dt + timedelta(days=61))
    assert st_day61["computed_stage"] == STATUS_EXPIRED_UNRESOLVED
    assert st_day61["is_expired"] is True


def test_status_transitions_and_audit_ledger_chain(temp_tracker):
    """Verify transitions record in SQLite and create a verifiable hash-chain in AuditLedger."""
    tracker, ledger = temp_tracker
    t0 = "2026-11-01T00:00:00+00:00"
    case_id = "CASE-TRANS-01"

    # Step 1: Clock creation logs to ledger
    tracker.create_sla_clock(case_id=case_id, t0_ts=t0)

    # Step 2: Customer submits explanation -> Officer logs review
    tracker.record_transition(
        case_id=case_id,
        new_status=STATUS_WITHIN_BANK_WINDOW,
        actor="OFFICER",
        reason="Customer submitted GST invoices; internal review initiated.",
        timestamp="2026-11-15T10:00:00+00:00",
    )

    # Step 3: Bank resolves as legitimate festival merchant
    tracker.record_transition(
        case_id=case_id,
        new_status=STATUS_RESOLVED_NO_ACTION,
        actor="OFFICER",
        reason="Verification complete. Account belongs to registered pandal artisan.",
        timestamp="2026-11-18T14:30:00+00:00",
    )

    # Verify updated SQLite state
    clock = tracker.get_clock(case_id)
    assert clock["current_status"] == STATUS_RESOLVED_NO_ACTION

    # Verify Audit Ledger has all 3 transitions chained
    grievances = ledger.get_grievances(case_id=case_id)
    assert len(grievances) == 3
    assert "SLA clock created" in grievances[0]["statement_text"]
    assert "GST invoices" in grievances[1]["statement_text"]
    assert "pandal artisan" in grievances[2]["statement_text"]

    # Full cryptographic chain verification must pass
    is_valid, errors = ledger.verify_chain("grievance_disagreement_log")
    assert is_valid is True
    assert len(errors) == 0


def test_expired_clocks_listing(temp_tracker):
    """Verify expired clocks are filtered properly."""
    tracker, _ = temp_tracker
    t0_old = datetime(2026, 9, 1, 0, 0, tzinfo=timezone.utc)
    t0_recent = datetime(2026, 11, 20, 0, 0, tzinfo=timezone.utc)

    tracker.create_sla_clock(case_id="CASE-OLD-EXPIRED", t0_ts=t0_old)
    tracker.create_sla_clock(case_id="CASE-RECENT-ACTIVE", t0_ts=t0_recent)

    as_of = datetime(2026, 11, 22, 0, 0, tzinfo=timezone.utc)
    expired_list = tracker.list_expired_clocks(as_of_ts=as_of)

    expired_case_ids = [c["case_id"] for c in expired_list]
    assert "CASE-OLD-EXPIRED" in expired_case_ids
    assert "CASE-RECENT-ACTIVE" not in expired_case_ids
