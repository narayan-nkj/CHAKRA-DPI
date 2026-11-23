"""Tests for Day 13: Probabilistic Calibration (Platt Scaling & Isotonic Regression).

Verifies:
1. Expected Calibration Error (ECE), MCE, and Brier score mathematical correctness.
2. Platt scaling fitting on validation logits and monotonic test transformation.
3. Isotonic regression fitting on validation probabilities.
4. Out-of-sample calibration error reduction on the TEST split (ECE <= 0.0500).
5. Generation of calibration curves and structured metric JSON.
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
from src.risk_service.calibration import (
    IsotonicCalibrator,
    PlattCalibrator,
    compute_calibration_metrics,
    run_calibration_pipeline,
)


def test_hand_computed_calibration_metrics():
    """Verify ECE and Brier score on a known hand-calculated toy sample.

    Setup:
    4 predictions:
      Bin 1 [0.0, 0.5):
        sample 1: pred=0.2, true=0
        sample 2: pred=0.4, true=1
        acc = (0 + 1) / 2 = 0.5, conf = (0.2 + 0.4) / 2 = 0.3
        gap = |0.5 - 0.3| = 0.2, weight = 2/4 = 0.5
      Bin 2 [0.5, 1.0]:
        sample 3: pred=0.7, true=1
        sample 4: pred=0.9, true=1
        acc = (1 + 1) / 2 = 1.0, conf = (0.7 + 0.9) / 2 = 0.8
        gap = |1.0 - 0.8| = 0.2, weight = 2/4 = 0.5

    Expected ECE: 0.5 * 0.2 + 0.5 * 0.2 = 0.2000
    Expected MCE: 0.2000
    Expected Brier: mean((0.2-0)^2 + (0.4-1)^2 + (0.7-1)^2 + (0.9-1)^2)
                  = (0.04 + 0.36 + 0.09 + 0.01) / 4 = 0.50 / 4 = 0.1250
    """
    y_true = np.array([0, 1, 1, 1])
    y_prob = np.array([0.2, 0.4, 0.7, 0.9])

    metrics = compute_calibration_metrics(y_true, y_prob, n_bins=2)
    assert pytest.approx(metrics["ece"], rel=1e-4) == 0.2000
    assert pytest.approx(metrics["mce"], rel=1e-4) == 0.2000
    assert pytest.approx(metrics["brier_score"], rel=1e-4) == 0.1250


def test_platt_calibrator_fitting():
    """Verify PlattCalibrator fits scalar parameters and produces valid probabilities."""
    logits = np.array([-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0])
    y = np.array([0, 0, 0, 0, 1, 1, 1])

    platt = PlattCalibrator()
    platt.fit(logits, y)

    assert platt.is_fitted
    assert platt.A > 0.0  # Monotonicity: higher logit gives higher probability

    p = platt.predict_proba(logits)
    assert p.shape == (len(logits), 2)
    assert np.all(p >= 0.0) and np.all(p <= 1.0)
    assert np.allclose(p.sum(axis=1), 1.0)
    # Strictly increasing
    assert np.all(np.diff(p[:, 1]) > 0.0)


def test_isotonic_calibrator_fitting():
    """Verify IsotonicCalibrator monotonic piecewise constant mapping."""
    probs = np.array([0.05, 0.15, 0.25, 0.60, 0.85])
    y = np.array([0, 0, 1, 0, 1])

    iso = IsotonicCalibrator()
    iso.fit(probs, y)

    assert iso.is_fitted
    p = iso.predict_proba(probs)
    assert p.shape == (len(probs), 2)
    assert np.all(p >= 0.0) and np.all(p <= 1.0)
    # Monotonic non-decreasing
    assert np.all(np.diff(p[:, 1]) >= 0.0)


def test_calibration_pipeline_ece_reduction_and_artifacts(tmp_path):
    """Verify full Day 13 calibration pipeline on real splits:
    1. Output artifacts exist (PNG and JSON) in tmp_path.
    2. Chosen calibrator (Platt) achieves Test ECE <= 0.0500.
    3. Status transition recommendation is CALIBRATED_UNVERIFIED_ADVISORY_ONLY.
    """
    out_dir = str(tmp_path / "calibration")
    results = run_calibration_pipeline(output_dir=out_dir)

    # Check artifacts
    assert os.path.exists(os.path.join(out_dir, "calibration_curves.png"))
    assert os.path.exists(os.path.join(out_dir, "calibration_metrics.json"))

    decision = results["calibration_decision"]
    assert decision["chosen_calibrator"] in ("platt", "isotonic")
    assert decision["meets_threshold"] is True
    assert decision["chosen_test_ece"] <= 0.0500, (
        f"Expected Test ECE <= 0.0500, got {decision['chosen_test_ece']}"
    )
    assert decision["recommended_risk_band_status"] == "CALIBRATED_UNVERIFIED_ADVISORY_ONLY"
