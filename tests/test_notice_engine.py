"""Unit and integration tests for Notice Engine (Guide Day 16 / Step 3).

Tests:
1. Multi-lingual customer notices (EN, BN, HI).
2. Certified legal and native-speaker review warning banners on BN and HI.
3. Surgical proportional lien math (Total - Disputed Lien = Unrestricted Livelihood).
4. Incorporation of Step 2 RBI SLA dates (d20, d30, d60).
5. Human-interpretable reason codes from the explainer.
6. FIU-IND STR JSON with "SYNTHETIC - NOT FOR FILING" marker.
7. NCRP JSON with "SYNTHETIC - NOT FOR FILING" marker and balance proportionality.
8. Persistence in customer_notices table and cryptographic hash-chain logging in AuditLedger.
"""

import json
import pytest

from src.compliance.audit_ledger import AuditLedger
from src.compliance.notice_engine import (
    LEGAL_REVIEW_NOTICE_BN,
    LEGAL_REVIEW_NOTICE_HI,
    SYNTHETIC_REGULATORY_MARKER,
    NoticeEngine,
)
from src.compliance.sla_tracker import SLATracker
from src.init_dbs import init_compliance_db


@pytest.fixture
def temp_engine(tmp_path):
    """Create a temporary NoticeEngine with isolated database."""
    db_path = str(tmp_path / "compliance_ledger.db")
    init_compliance_db(db_path)
    ledger = AuditLedger(db_path=db_path)
    tracker = SLATracker(db_path=db_path, ledger=ledger)
    engine = NoticeEngine(db_path=db_path, ledger=ledger, sla_tracker=tracker)
    return engine, ledger, tracker


def test_proportional_lien_math(temp_engine):
    """Verify surgical proportional lien arithmetic prevents blanket freezes."""
    engine, _, _ = temp_engine

    # Standard case: Total 85,000, Disputed 2,500 -> 82,500 unrestricted
    math1 = engine.format_lien_math(total_balance_inr=85000.0, disputed_lien_inr=2500.0)
    assert math1["total_balance_inr"] == 85000.0
    assert math1["disputed_lien_inr"] == 2500.0
    assert math1["unrestricted_balance_inr"] == 82500.0

    # Disputed amount exceeds total balance -> capped at total balance, unrestricted 0
    math2 = engine.format_lien_math(total_balance_inr=1000.0, disputed_lien_inr=5000.0)
    assert math2["total_balance_inr"] == 1000.0
    assert math2["disputed_lien_inr"] == 1000.0
    assert math2["unrestricted_balance_inr"] == 0.0

    # Negative input protection
    math3 = engine.format_lien_math(total_balance_inr=-100.0, disputed_lien_inr=-50.0)
    assert math3["total_balance_inr"] == 0.0
    assert math3["disputed_lien_inr"] == 0.0
    assert math3["unrestricted_balance_inr"] == 0.0


def test_customer_notice_en(temp_engine):
    """Verify English customer notice generation with explainer reason codes and SLA dates."""
    engine, ledger, tracker = temp_engine
    case_id = "CASE-SYN-0042"
    t0 = "2026-11-22T10:00:00+00:00"

    # Initialize SLA clock
    tracker.create_sla_clock(case_id=case_id, t0_ts=t0)

    explainer_payload = {
        "reason_codes": [
            {"code": "RC_HIGH_PASS_THROUGH_VELOCITY", "description": "Rapid pass-through velocity detected."},
            {"code": "RC_DORMANCY_SPIKE", "description": "Sudden surge on previously dormant account."},
        ]
    }

    notice = engine.generate_customer_notice(
        case_id=case_id,
        language="EN",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
        explainer_payload=explainer_payload,
        generated_at=t0,
    )

    assert notice["language"] == "EN"
    assert notice["case_id"] == case_id
    assert notice["total_balance_inr"] == 85000.0
    assert notice["disputed_lien_inr"] == 2500.0
    assert notice["unrestricted_balance_inr"] == 82500.0
    assert notice["legal_review_required"] is False

    body = notice["notice_body"]
    assert "ADVISORY NOTICE CONCERNING PROVISIONAL DISPUTED TRANSACTION LIEN" in body
    assert "INR 85,000.00" in body
    assert "INR 2,500.00" in body
    assert "INR 82,500.00" in body
    assert "RC_HIGH_PASS_THROUGH_VELOCITY" in body
    assert "RC_DORMANCY_SPIKE" in body
    assert "Day 20 Customer Explanation Due:  2026-12-12" in body
    assert "Day 30 Bank Decision Deadline:    2026-12-22" in body
    assert "Day 60 Law Enforcement Hard Cap:  2027-01-21" in body

    # Verify database persistence
    saved_notices = engine.get_notices_for_case(case_id)
    assert len(saved_notices) == 1
    assert saved_notices[0]["language"] == "EN"

    # Verify audit ledger cryptographic hash chain
    is_valid, errors = ledger.verify_chain("grievance_disagreement_log")
    assert is_valid is True
    assert len(errors) == 0


def test_customer_notice_bn_and_hi_legal_warnings(temp_engine):
    """Verify Bengali and Hindi notices include certified legal review warning banners."""
    engine, _, _ = temp_engine
    case_id = "CASE-VERNACULAR-01"

    # Generate Bengali Notice
    notice_bn = engine.generate_customer_notice(
        case_id=case_id,
        language="BN",
        total_balance_inr=50000.0,
        disputed_lien_inr=5000.0,
    )
    assert notice_bn["language"] == "BN"
    assert notice_bn["legal_review_required"] is True
    assert LEGAL_REVIEW_NOTICE_BN in notice_bn["notice_body"]
    assert "সাময়িক বিতর্কিত লেনদেন লিয়েন সম্পর্কিত সংবিধিবদ্ধ পরামর্শ বিজ্ঞপ্তি" in notice_bn["notice_body"]
    assert "INR 45,000.00" in notice_bn["notice_body"]

    # Generate Hindi Notice
    notice_hi = engine.generate_customer_notice(
        case_id=case_id,
        language="HI",
        total_balance_inr=50000.0,
        disputed_lien_inr=5000.0,
    )
    assert notice_hi["language"] == "HI"
    assert notice_hi["legal_review_required"] is True
    assert LEGAL_REVIEW_NOTICE_HI in notice_hi["notice_body"]
    assert "विवादित लेनदेन के आनुपातिक ग्रहणाधिकार" in notice_hi["notice_body"]
    assert "INR 45,000.00" in notice_hi["notice_body"]


def test_fiu_str_regulatory_format(temp_engine):
    """Verify FIU-IND STR JSON generation with synthetic regulatory marker."""
    engine, _, tracker = temp_engine
    case_id = "CASE-STR-01"
    tracker.create_sla_clock(case_id=case_id, t0_ts="2026-11-22T00:00:00+00:00")

    str_json = engine.generate_fiu_str(
        case_id=case_id,
        target_token="7327003b7520c87f" * 4,
        score_p=0.9621,
        score_band="PRIORITY",
        disputed_amount_inr=500000.0,
        reason_codes=[{"code": "RC_HIGH_PASS_THROUGH_VELOCITY", "value": 0.94}],
        source_bank_id="BANK_C",
    )

    assert str_json["regulatory_marker"] == SYNTHETIC_REGULATORY_MARKER
    assert str_json["synthetic_data_indicator"] is True
    assert "NOT FOR OFFICIAL FILING" in str_json["disclaimer"]
    assert str_json["report_metadata"]["reporting_entity"] == "BANK_C"
    assert str_json["subject_intelligence"]["calibrated_risk_score"] == 0.9621
    assert str_json["subject_intelligence"]["advisory_band"] == "PRIORITY"
    assert str_json["statutory_sla_clock"]["d20_explanation_due"] == "2026-12-12T00:00:00+00:00"


def test_ncrp_incident_json(temp_engine):
    """Verify NCRP reporting format with proportionality and synthetic markers."""
    engine, _, tracker = temp_engine
    case_id = "CASE-NCRP-01"
    tracker.create_sla_clock(case_id=case_id, t0_ts="2026-11-22T00:00:00+00:00")

    ncrp = engine.generate_ncrp_json(
        case_id=case_id,
        target_token="abcdef0123456789" * 4,
        disputed_lien_inr=2500.0,
        unrestricted_balance_inr=82500.0,
    )

    assert ncrp["regulatory_marker"] == SYNTHETIC_REGULATORY_MARKER
    assert ncrp["synthetic_data_indicator"] is True
    assert "NOT FOR OFFICIAL SUBMISSION" in ncrp["disclaimer"]
    assert ncrp["ncrp_incident"]["proportional_action"]["lien_applied_inr"] == 2500.0
    assert ncrp["ncrp_incident"]["proportional_action"]["unrestricted_livelihood_balance_inr"] == 82500.0
    assert ncrp["ncrp_incident"]["proportional_action"]["full_account_freeze_suppressed"] is True


def test_invalid_language_rejection(temp_engine):
    """Verify unsupported languages are rejected."""
    engine, _, _ = temp_engine
    with pytest.raises(ValueError, match="Unsupported language"):
        engine.generate_customer_notice(
            case_id="CASE-ERR",
            language="FR",  # Unsupported
            total_balance_inr=1000.0,
            disputed_lien_inr=100.0,
        )
