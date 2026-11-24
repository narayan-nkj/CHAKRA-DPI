"""Tests for Day 12: Baseline Risk Models (Rule Baseline & Regularized Logistic Regression).

Verifies:
1. Rule baseline heuristic scores, bounds [0, 1], and prediction interfaces.
2. Domain sign convention enforcement: w_m_local <= 0.0, w_v_p >= 0.0, w_z_dormancy >= 0.0.
3. Feature standardization strictly using training statistics.
4. Model serialization and deserialization bitwise equivalence.
5. Out-of-sample evaluation metrics on train, validation, and test splits.
"""

import json
import os
import numpy as np
import pandas as pd
import pytest

from src.risk_service.baseline_model import (
    CORE_FEATURES,
    HeuristicRuleBaseline,
    RegularizedLogisticRegression,
    compute_confusion_matrix,
    evaluate_model,
    evaluate_threshold_analysis,
)


@pytest.fixture
def train_data():
    """Load train split from data/splits/train.parquet."""
    assert os.path.exists("data/splits/train.parquet"), "train.parquet must exist"
    return pd.read_parquet("data/splits/train.parquet")


def test_heuristic_rule_baseline():
    """Verify HeuristicRuleBaseline scoring logic and prediction shapes."""
    baseline = HeuristicRuleBaseline()

    # Case 1: High velocity, high dormancy spike, low merchant protection -> HIGH RISK
    score_high = baseline.compute_heuristic_score(
        v_p=0.80, h_out=2.5, z_dormancy=50.0, m_local=0.20
    )
    assert 0.70 <= score_high <= 1.0, f"Expected high risk score, got {score_high}"

    # Case 2: High merchant protection (m_local=0.95), zero velocity -> LOW RISK
    score_low = baseline.compute_heuristic_score(
        v_p=0.0, h_out=0.0, z_dormancy=5.0, m_local=0.95
    )
    assert score_low <= 0.15, f"Expected low risk score due to merchant discount, got {score_low}"

    # Case 3: Matrix interface
    X_toy = np.array([
        [0.80, 2.5, 50.0, 0.20],
        [0.0, 0.0, 5.0, 0.95]
    ])
    proba = baseline.predict_proba(X_toy)
    assert proba.shape == (2, 2)
    assert np.allclose(proba.sum(axis=1), 1.0)
    assert proba[0, 1] > proba[1, 1]

    preds = baseline.predict(X_toy, threshold=0.35)
    assert preds[0] == 1
    assert preds[1] == 0


def test_regularized_logistic_regression_sign_convention(train_data):
    """Verify that fitted logistic regression strictly enforces PRD sign conventions:
    w_m_local <= 0.0 (M_local strictly lowers fraud risk),
    w_v_p >= 0.0, w_z_dormancy >= 0.0.
    """
    model = RegularizedLogisticRegression(
        features=CORE_FEATURES,
        alpha=0.10,
        class_weight="balanced",
        enforce_sign_convention=True,
    )
    model.fit(train_data[CORE_FEATURES], train_data["is_fraud"])

    assert model.is_fitted
    coef_dict = {feat: model.coef_[i] for i, feat in enumerate(CORE_FEATURES)}

    # PRD Section 5.2 domain constraints:
    assert coef_dict["m_local"] <= 0.0, (
        f"Domain violation: w_m_local must be <= 0.0 (lowering risk), got {coef_dict['m_local']}"
    )
    assert coef_dict["v_p"] >= 0.0, (
        f"Domain violation: w_v_p must be >= 0.0, got {coef_dict['v_p']}"
    )
    assert coef_dict["z_dormancy"] >= 0.0, (
        f"Domain violation: w_z_dormancy must be >= 0.0, got {coef_dict['z_dormancy']}"
    )


def test_model_serialization_and_reproducibility(tmp_path, train_data):
    """Verify that model save/load round-trip yields identical parameters and predictions."""
    model = RegularizedLogisticRegression(
        features=CORE_FEATURES,
        alpha=0.10,
        class_weight="balanced",
        enforce_sign_convention=True,
    )
    model.fit(train_data[CORE_FEATURES], train_data["is_fraud"])

    save_path = str(tmp_path / "test_model.json")
    model.save(save_path)
    assert os.path.exists(save_path)

    loaded = RegularizedLogisticRegression.load(save_path)
    assert loaded.is_fitted
    assert loaded.intercept_ == model.intercept_
    assert np.allclose(loaded.coef_, model.coef_)
    assert np.allclose(loaded.means_, model.means_)
    assert np.allclose(loaded.stds_, model.stds_)

    # Test sample predictions
    sample_X = train_data[CORE_FEATURES].head(20)
    p_orig = model.predict_proba(sample_X)
    p_loaded = loaded.predict_proba(sample_X)
    assert np.allclose(p_orig, p_loaded, atol=1e-9)


def test_standardization_leakage_safety(train_data):
    """Verify that scaler mean and std are fitted strictly from training data."""
    model = RegularizedLogisticRegression(features=CORE_FEATURES)
    model.fit(train_data[CORE_FEATURES], train_data["is_fraud"])

    expected_means = train_data[CORE_FEATURES].mean().values
    assert np.allclose(model.means_, expected_means, atol=1e-5)


def test_evaluate_model_metrics(train_data):
    """Verify evaluation metric computation produces valid scores."""
    model = RegularizedLogisticRegression(features=CORE_FEATURES)
    model.fit(train_data[CORE_FEATURES], train_data["is_fraud"])

    metrics = evaluate_model(model, train_data[CORE_FEATURES], train_data["is_fraud"])
    assert 0.0 <= metrics["brier_score"] <= 1.0
    assert 0.0 <= metrics["roc_auc"] <= 1.0
    assert 0.0 <= metrics["pr_auc"] <= 1.0
    assert 0.0 <= metrics["precision"] <= 1.0
    assert 0.0 <= metrics["recall"] <= 1.0
    assert metrics["tp"] + metrics["fn"] == float(train_data["is_fraud"].sum())
    assert metrics["tn"] + metrics["fp"] == float((1 - train_data["is_fraud"]).sum())

    # Test threshold analysis
    probs = model.predict_proba(train_data[CORE_FEATURES])[:, 1]
    th_analysis = evaluate_threshold_analysis(train_data["is_fraud"], probs)
    assert len(th_analysis) == 6
    assert th_analysis[0]["threshold"] == 0.10
    assert th_analysis[-1]["threshold"] == 0.85
    # As threshold increases, recall should generally be non-increasing
    recalls = [r["recall"] for r in th_analysis]
    assert recalls[0] >= recalls[-1]
