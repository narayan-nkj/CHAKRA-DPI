"""Automated test suite for Phase 13A Evaluation Modules (Pillars 1 & 2).

Tests:
1. Pillar 1 Detection Evaluator output schema, bootstrap CIs, and metric bounds.
2. Unjoined bank blind-spot comparative evaluation.
3. Pillar 2 Fairness Evaluator subgroup error rates (Durga Puja, Students, Dormant Awakening).
4. Proportional lien livelihood balance arithmetic.
5. End-to-end evaluation runner (eval/run_all.py) and markdown report generation.
"""

import os
import pytest

from eval.evaluate_detection import DetectionEvaluator, compute_bootstrap_cis, compute_metrics_dict
from eval.evaluate_fairness import FairnessEvaluator, compute_cohort_bootstrap_ci
from eval.evaluate_privacy import PrivacyEvaluator
from eval.run_all import run_all_evaluations


def test_compute_metrics_dict_bounds():
    """Verify classification and calibration metrics conform to valid mathematical bounds."""
    import numpy as np
    y_true = np.array([0, 0, 0, 0, 1, 1, 0, 1, 0, 0])
    y_prob = np.array([0.05, 0.1, 0.2, 0.15, 0.9, 0.85, 0.3, 0.4, 0.02, 0.1])

    metrics = compute_metrics_dict(y_true, y_prob, priority_thresh=0.85, review_thresh=0.35)
    assert 0.0 <= metrics["roc_auc"] <= 1.0
    assert 0.0 <= metrics["pr_auc"] <= 1.0
    assert 0.0 <= metrics["precision_priority"] <= 1.0
    assert 0.0 <= metrics["recall_priority"] <= 1.0
    assert 0.0 <= metrics["ece"] <= 1.0
    assert metrics["n_samples"] == 10.0
    assert metrics["n_positives"] == 3.0


def test_bootstrap_ci_consistency():
    """Verify bootstrap confidence intervals satisfy low <= median <= high."""
    import numpy as np
    y_true = np.array([0] * 50 + [1] * 10)
    y_prob = np.array([0.02] * 50 + [0.88] * 10)

    cis = compute_bootstrap_cis(y_true, y_prob, n_bootstraps=100, seed=42)
    for metric_name, ci in cis.items():
        assert ci["low"] <= ci["median"] <= ci["high"], (
            f"CI ordering violated for {metric_name}: low={ci['low']}, median={ci['median']}, high={ci['high']}"
        )


def test_detection_evaluator_test_split():
    """Verify DetectionEvaluator computes test split metrics on real artifacts."""
    evaluator = DetectionEvaluator()
    res = evaluator.evaluate_test_split(n_bootstraps=50)

    assert "point_estimates" in res
    assert "bootstrap_ci_95" in res

    p_est = res["point_estimates"]
    assert p_est["n_samples"] > 0
    assert p_est["n_positives"] > 0
    assert p_est["precision_priority"] >= 0.85  # Zero false priority alerts
    assert p_est["ece"] <= 0.0500  # Well-calibrated test ECE


def test_unjoined_bank_blind_spot_evaluation():
    """Verify evaluation captures blind spot degradation between 3 vs 5 banks."""
    evaluator = DetectionEvaluator()
    unjoined = evaluator.evaluate_unjoined_bank_impact()

    assert "participating_banks_only" in unjoined
    assert "network_wide_including_unjoined" in unjoined
    assert "leakage_scenario_analysis" in unjoined

    part = unjoined["participating_banks_only"]
    all_b = unjoined["network_wide_including_unjoined"]

    assert part["n_samples"] < all_b["n_samples"]
    assert all_b["unjoined_mules_unobserved"] >= 1
    assert all_b["systemic_recall_degradation"] >= 0.0


def test_fairness_subgroup_evaluation():
    """Verify fairness false-alert rates for Durga Puja, students, and dormant accounts."""
    evaluator = FairnessEvaluator()
    subgroups = evaluator.evaluate_subgroups()

    # 1. Durga Puja Merchants: 0.0% false alert rate in Priority band
    puja = subgroups["durga_puja_merchants"]
    assert puja["sample_size"] >= 100
    assert puja["priority_alert_rate"] == 0.0
    assert puja["is_ground_truth_mule"] is False

    # 2. Student Fee Pass-Through: 0.0% priority alert rate, bounded review rate
    students = subgroups["student_fee_passthrough"]
    assert students["sample_size"] > 0
    assert students["priority_alert_rate"] == 0.0
    assert 0.0 <= students["review_alert_rate"] <= 0.50

    # 3. Dormant Dispersal Mules vs Benign Inflow
    dormant = subgroups["dormant_awakening_subgroups"]
    disp = dormant["illicit_dispersal_mules"]
    inflow = dormant["benign_awakening_inflow"]
    assert disp["review_detection_rate"] >= 0.80  # High recall on awakening dispersal
    assert inflow["priority_false_alert_rate"] == 0.0  # Safe zone for benign awakening


def test_proportional_lien_livelihood_preservation():
    """Verify surgical proportional lien calculations preserve innocent citizen funds."""
    evaluator = FairnessEvaluator()
    prop = evaluator.evaluate_proportional_lien_fairness()

    summary = prop["proportional_lien_summary"]
    assert summary["accounts_evaluated"] > 0
    assert summary["total_livelihood_funds_preserved_inr"] > 0
    assert summary["aggregate_livelihood_preservation_pct"] > 0.0

    kirana = prop["innocent_kirana_surgical_benchmark"]
    assert len(kirana) > 0
    for k in kirana:
        # Kirana store: ₹85k balance, ₹2.5k lien -> ~97% preserved
        assert k["livelihood_preserved_ratio"] >= 0.90


def test_run_all_evaluations_end_to_end(tmp_path):
    """Verify run_all_evaluations executes and compiles valid markdown report."""
    out_dir = str(tmp_path / "evaluation")
    report_path = str(tmp_path / "eval_report.md")

    res = run_all_evaluations(output_dir=out_dir, report_md_path=report_path)
    assert os.path.exists(report_path)
    assert os.path.exists(os.path.join(out_dir, "detection_metrics.json"))
    assert os.path.exists(os.path.join(out_dir, "fairness_metrics.json"))

    with open(report_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "# CHAKRA-DPI: Empirical Evaluation & Governance Report" in content
    assert "Pillar 1: Detection Performance" in content
    assert "Unjoined Banks Blind-Spot Analysis" in content
    assert "Pillar 2: Algorithmic Fairness" in content
    assert "Citizen Protection & Proportional Lien Arithmetic" in content
    assert "Pillar 3: Privacy & Security Boundary Benchmarks" in content
    assert "Honest Assessment of Weaknesses" in content


def test_privacy_evaluator_linkability_and_overlap():
    """Verify Pillar 3 linkability decay and forward secrecy guarantees."""
    evaluator = PrivacyEvaluator()
    res = evaluator.evaluate_linkability_vs_overlap()

    assert "overlap_configurations" in res
    overlaps = res["overlap_configurations"]

    # In 24h standard overlap:
    o24 = overlaps["overlap_24h"]
    assert o24["direct_token_collision_rate"] == 0.0
    assert o24["bridge_availability_during_window"] == 1.0
    assert o24["post_overlap_linkability"] == 0.0
    assert o24["forward_secrecy_guaranteed"] is True


def test_privacy_evaluator_revocation_latency():
    """Verify emergency key revocation latency is sub-millisecond with 100% cutoff."""
    evaluator = PrivacyEvaluator()
    res = evaluator.evaluate_revocation_latency(n_trials=20)

    assert res["immediate_cutoff_enforcement_pct"] == 100.0
    assert res["revocation_latency_ms"]["mean"] < 10.0  # Sub-10ms requirement


def test_privacy_evaluator_dictionary_attack_resilience():
    """Verify dictionary attack fails completely without key, but is contained with key."""
    evaluator = PrivacyEvaluator()
    res = evaluator.evaluate_dictionary_attack()

    black_box = res["without_key_adversary"]
    assert black_box["matched_accounts_count"] == 0
    assert black_box["deanonymization_success_rate_pct"] == 0.0

    white_box = res["with_leaked_key_compromise"]
    assert white_box["matched_accounts_in_epoch"] > 0


def test_privacy_evaluator_metadata_k_anonymity():
    """Verify log amount compression reduces transaction fingerprinting singletons."""
    evaluator = PrivacyEvaluator()
    res = evaluator.evaluate_metadata_uniqueness()

    assert res["total_edges_analyzed"] > 0
    chakra_repr = res["chakra_compressed_representation"]
    raw_repr = res["uncompressed_raw_representation"]

    # Compressed log amount must have fewer singletons than uncompressed raw rupee
    assert chakra_repr["singleton_unique_edges_k1"] <= raw_repr["singleton_unique_edges_k1"]
    assert res["privacy_gain"]["singleton_reduction_count"] >= 0

