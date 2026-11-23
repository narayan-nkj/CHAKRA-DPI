"""Tests for Day 14: Explainability, Reason Codes & Protected Attributes Guard.

Verifies:
1. Linear additive signed feature contributions: logit = b + sum_i C_i.
2. Intercept isolated as population base rate prior.
3. Reason codes accurately reflect dominant risk/mitigating drivers.
4. Strict enforcement of PRD 2.2 / NFR Protected Attributes Blocklist.
5. Hard Negative Evaluation:
   - Durga Puja Kirana merchant surge false alert rate is 0.0%.
   - Student tuition fee pass-through priority alert rate is 0.0%.
"""

import json
import os
import numpy as np
import pandas as pd
import pytest

from src.risk_service.baseline_model import (
    CORE_FEATURES,
    RegularizedLogisticRegression,
)
from src.risk_service.calibration import PlattCalibrator
from src.risk_service.explainer import (
    PROTECTED_ATTRIBUTES_BLOCKLIST,
    RiskExplainer,
    assert_no_protected_attributes,
    evaluate_hard_negatives,
)


@pytest.fixture
def fitted_explainer():
    """Load fitted baseline model and calibrator for explainer tests."""
    model_path = "data/models/baseline_lr.json"
    assert os.path.exists(model_path), "baseline_lr.json must exist"
    model = RegularizedLogisticRegression.load(model_path)

    cal_path = "docs/generated/calibration/calibration_metrics.json"
    assert os.path.exists(cal_path), "calibration_metrics.json must exist"
    with open(cal_path, "r", encoding="utf-8") as f:
        cal_data = json.load(f)

    platt = PlattCalibrator()
    platt.A = cal_data["platt_parameters"]["A"]
    platt.B = cal_data["platt_parameters"]["B"]
    platt.is_fitted = True

    return RiskExplainer(model=model, calibrator=platt)


def test_signed_contributions_mathematical_identity(fitted_explainer):
    """Verify exact linear additive attribution: raw_logit == intercept + sum(C_i)."""
    feat_dict = {
        "v_p": 0.45,
        "h_out": 2.10,
        "z_dormancy": 35.0,
        "m_local": 0.85,
    }

    exp = fitted_explainer.explain(token="test_tok_01", feature_dict=feat_dict)

    # Invariant: raw_logit == intercept + sum(C_i)
    total_reconstructed = exp.intercept + sum(exp.feature_contributions.values())
    assert pytest.approx(exp.raw_logit, abs=1e-5) == total_reconstructed

    # Sign convention check on contributions:
    # High m_local (0.85) is well above mean (~0.53) -> standardized x_m > 0
    # Since w_m_local <= 0, C_m_local must be <= 0 (risk mitigating)!
    assert exp.feature_contributions["m_local"] <= 0.0, (
        f"Expected negative risk contribution for high M_local, got {exp.feature_contributions['m_local']}"
    )


def test_reason_codes_generation(fitted_explainer):
    """Verify that reason codes reflect risk drivers and mitigations."""
    # Scenario A: Dormant awakening mule
    exp_mule = fitted_explainer.explain(
        token="tok_mule",
        feature_dict={"v_p": 0.75, "h_out": 2.5, "z_dormancy": 500.0, "m_local": 0.20},
    )
    codes_mule = [rc["code"] for rc in exp_mule.reason_codes]
    assert "RC_DORMANCY_SPIKE" in codes_mule or "RC_HIGH_PASS_THROUGH_VELOCITY" in codes_mule

    # Scenario B: Kirana merchant during festival surge
    exp_merchant = fitted_explainer.explain(
        token="tok_merchant",
        feature_dict={"v_p": 0.0, "h_out": 0.0, "z_dormancy": 35.0, "m_local": 0.95},
    )
    codes_merchant = [rc["code"] for rc in exp_merchant.reason_codes]
    assert "RC_LOCAL_MERCHANT_PROTECTION" in codes_merchant


def test_protected_attributes_blocklist_enforcement():
    """Verify that assert_no_protected_attributes raises ValueError when demographic attributes are present."""
    # 1. Clean payload should pass without exception
    clean_payload = {
        "token": "a" * 64,
        "score_p": 0.45,
        "feature_contributions": {"v_p": 0.2, "z_dormancy": 0.1},
        "reason": "Rapid pass-through velocity observed.",
    }
    assert_no_protected_attributes(clean_payload)

    # 2. Blocked attributes must raise ValueError
    for blocked_attr in ["gender", "religion", "caste", "language", "location"]:
        dirty_payload_key = dict(clean_payload)
        dirty_payload_key[blocked_attr] = "some_value"
        with pytest.raises(ValueError, match="Protected demographic attribute"):
            assert_no_protected_attributes(dirty_payload_key)

        dirty_payload_text = dict(clean_payload)
        dirty_payload_text["reason"] = f"Account flagged due to customer {blocked_attr} classification."
        with pytest.raises(ValueError, match="Protected demographic attribute"):
            assert_no_protected_attributes(dirty_payload_text)


def test_hard_negative_evaluation(tmp_path):
    """Verify Durga Puja and Student pass-through false-alert rates and report generation."""
    report_path = str(tmp_path / "hard_negatives_report.md")
    summary = evaluate_hard_negatives(output_report_path=report_path)

    assert os.path.exists(report_path)

    # Durga Puja Kirana surge: false priority alert rate must be 0.0%
    puja = summary["puja_summary"]
    assert puja["count"] > 0
    assert puja["priority_false_alert_rate"] == 0.0, (
        f"Fairness failure: Durga Puja priority alert rate must be 0.0%, got {puja['priority_false_alert_rate']}"
    )
    assert puja["review_false_alert_rate"] == 0.0, (
        f"Fairness failure: Durga Puja review alert rate must be 0.0%, got {puja['review_false_alert_rate']}"
    )

    # Student fee pass-through: priority false alert rate must be 0.0%
    student = summary["student_summary"]
    assert student["count"] > 0
    assert student["priority_false_alert_rate"] == 0.0, (
        f"Student priority false alert rate must be 0.0%, got {student['priority_false_alert_rate']}"
    )
    # Review alert rate is documented as an honest finding (<= 15%)
    assert student["review_false_alert_rate"] <= 0.15, (
        f"Unexpectedly high student review alert rate: {student['review_false_alert_rate']}"
    )
