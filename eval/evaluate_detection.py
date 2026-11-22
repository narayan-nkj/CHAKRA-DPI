"""Pillar 1: Detection Performance Evaluation Module.

Implements Guide Day 19 / PRD Section 6 (Pillar 1) & Prompt 13(a):
1. Test Split Evaluation:
   - Evaluated on the chronological TEST split (data/splits/test.parquet).
   - Loads regularized Logistic Regression model and Platt calibrator.
2. Comprehensive Metrics:
   - ROC-AUC, PR-AUC (Average Precision).
   - Priority Alert threshold (>= 0.85): Precision, Recall, F1.
   - Additional Review threshold (>= 0.35): Precision, Recall, F1.
   - Brier Score, Expected Calibration Error (ECE), and Log Loss.
3. Non-Parametric Bootstrap Confidence Intervals:
   - Computes 95% confidence intervals (2.5th and 97.5th percentiles) over 1,000 resamples.
   - Fixed random seed (seed=42) for deterministic reproducibility.
4. With and Without Unjoined Banks (D, E) Analysis:
   - Evaluates performance across participating banks (BANK_A, BANK_B, BANK_C) vs
     network-wide ground truth including unjoined bank blind spots (BANK_D, BANK_E).
   - Analyzes unjoined leakage scenarios to quantify blind-spot degradation.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

from src.risk_service.baseline_model import CORE_FEATURES, RegularizedLogisticRegression
from src.risk_service.calibration import PlattCalibrator, compute_calibration_metrics


def compute_metrics_dict(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    priority_thresh: float = 0.85,
    review_thresh: float = 0.35,
) -> Dict[str, float]:
    """Calculate point estimates for core classification and calibration metrics."""
    n_samples = len(y_true)
    n_pos = int(np.sum(y_true == 1))

    if n_pos == 0 or n_pos == n_samples:
        roc_auc = 0.5
        pr_auc = float(n_pos / max(1, n_samples))
    else:
        roc_auc = float(roc_auc_score(y_true, y_prob))
        pr_auc = float(average_precision_score(y_true, y_prob))

    # Priority band predictions (p >= 0.85)
    y_pred_priority = (y_prob >= priority_thresh).astype(int)
    prec_priority = float(precision_score(y_true, y_pred_priority, zero_division=0))
    rec_priority = float(recall_score(y_true, y_pred_priority, zero_division=0))
    f1_priority = float(f1_score(y_true, y_pred_priority, zero_division=0))

    # Additional review band predictions (p >= 0.35)
    y_pred_review = (y_prob >= review_thresh).astype(int)
    prec_review = float(precision_score(y_true, y_pred_review, zero_division=0))
    rec_review = float(recall_score(y_true, y_pred_review, zero_division=0))
    f1_review = float(f1_score(y_true, y_pred_review, zero_division=0))

    brier = float(brier_score_loss(y_true, y_prob))
    clipped_p = np.clip(y_prob, 1e-12, 1.0 - 1e-12)
    nll = float(log_loss(y_true, clipped_p))
    cal_res = compute_calibration_metrics(y_true, y_prob, n_bins=10)

    return {
        "n_samples": float(n_samples),
        "n_positives": float(n_pos),
        "prevalence": float(n_pos / max(1, n_samples)),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "precision_priority": round(prec_priority, 4),
        "recall_priority": round(rec_priority, 4),
        "f1_priority": round(f1_priority, 4),
        "precision_review": round(prec_review, 4),
        "recall_review": round(rec_review, 4),
        "f1_review": round(f1_review, 4),
        "brier_score": round(brier, 6),
        "log_loss": round(nll, 6),
        "ece": round(float(cal_res["ece"]), 6),
        "mce": round(float(cal_res["mce"]), 6),
    }


def compute_bootstrap_cis(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bootstraps: int = 1000,
    seed: int = 42,
    ci_level: float = 0.95,
) -> Dict[str, Dict[str, float]]:
    """Compute empirical non-parametric bootstrap confidence intervals."""
    rng = np.random.RandomState(seed)
    n = len(y_true)
    alpha = (1.0 - ci_level) / 2.0

    boot_metrics: Dict[str, List[float]] = {
        "roc_auc": [],
        "pr_auc": [],
        "precision_priority": [],
        "recall_priority": [],
        "f1_priority": [],
        "precision_review": [],
        "recall_review": [],
        "f1_review": [],
        "ece": [],
        "brier_score": [],
    }

    for _ in range(n_bootstraps):
        idx = rng.randint(0, n, size=n)
        sample_y = y_true[idx]
        sample_p = y_prob[idx]

        # Ensure sample has both classes for ranking metrics
        if np.sum(sample_y == 1) == 0:
            continue

        res = compute_metrics_dict(sample_y, sample_p)
        for k in boot_metrics:
            boot_metrics[k].append(res[k])

    cis: Dict[str, Dict[str, float]] = {}
    for k, values in boot_metrics.items():
        if values:
            low = float(np.percentile(values, alpha * 100))
            high = float(np.percentile(values, (1.0 - alpha) * 100))
            median = float(np.median(values))
            cis[k] = {
                "low": round(low, 4),
                "high": round(high, 4),
                "median": round(median, 4),
            }
        else:
            cis[k] = {"low": 0.0, "high": 0.0, "median": 0.0}

    return cis


class DetectionEvaluator:
    """Evaluates Pillar 1 Detection Performance on chronological test splits."""

    def __init__(
        self,
        model_path: str = "data/models/baseline_lr.json",
        cal_metrics_path: str = "docs/generated/calibration/calibration_metrics.json",
        test_split_path: str = "data/splits/test.parquet",
        labels_path: str = "data/ground_truth/labels.csv",
        seed: int = 42,
    ) -> None:
        self.model_path = model_path
        self.cal_metrics_path = cal_metrics_path
        self.test_split_path = test_split_path
        self.labels_path = labels_path
        self.seed = seed

        self.model = RegularizedLogisticRegression.load(self.model_path)
        self.calibrator = self._load_calibrator()
        self.test_df = self._load_test_data()

    def _load_calibrator(self) -> PlattCalibrator:
        """Initialize Platt calibrator with persisted parameters."""
        cal = PlattCalibrator()
        if os.path.exists(self.cal_metrics_path):
            with open(self.cal_metrics_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            cal.A = float(data.get("platt_parameters", {}).get("A", 1.0))
            cal.B = float(data.get("platt_parameters", {}).get("B", 0.0))
            cal.is_fitted = True
        return cal

    def _load_test_data(self) -> pd.DataFrame:
        """Load test split with features and ground truth labels."""
        if self.test_split_path.endswith(".parquet") and os.path.exists(self.test_split_path):
            df = pd.read_parquet(self.test_split_path)
        else:
            csv_path = self.test_split_path.replace(".parquet", ".csv")
            df = pd.read_csv(csv_path)

        # Compute raw logits and calibrated probabilities
        X = df[CORE_FEATURES].values
        logits = self.model.decision_function(X)
        probs = self.calibrator.predict_proba(logits)[:, 1]

        df["raw_logit"] = logits
        df["prob_calibrated"] = probs
        return df

    def evaluate_test_split(
        self, n_bootstraps: int = 1000
    ) -> Dict[str, Any]:
        """Compute full test split metrics with bootstrap confidence intervals."""
        y_true = self.test_df["is_mule"].values.astype(int)
        y_prob = self.test_df["prob_calibrated"].values.astype(float)

        point_est = compute_metrics_dict(y_true, y_prob)
        ci_est = compute_bootstrap_cis(
            y_true, y_prob, n_bootstraps=n_bootstraps, seed=self.seed
        )

        return {
            "point_estimates": point_est,
            "bootstrap_ci_95": ci_est,
            "n_bootstraps": n_bootstraps,
            "seed": self.seed,
        }

    def evaluate_unjoined_bank_impact(self) -> Dict[str, Any]:
        """Evaluate detection performance with and without unjoined banks (BANK_D, BANK_E).

        Analysis:
        1. Participating-Only (Standard): Scored records in central relay (Banks A, B, C).
        2. With Unjoined Banks (System-Wide Ground Truth): Includes ground-truth accounts
           at unjoined banks (BANK_D, BANK_E) which are completely undetected by the central
           relay because unjoined institutions do not share edge streams.
        3. Egress Leakage Slices: Dissects flows terminating at unjoined banks (unjoined_leakage).
        """
        # 1. Participating banks test split (Standard Central View)
        y_part = self.test_df["is_mule"].values.astype(int)
        p_part = self.test_df["prob_calibrated"].values.astype(float)
        part_metrics = compute_metrics_dict(y_part, p_part)

        # 2. Network-Wide Ground Truth Impact (Counterfactual / Real World Gap)
        # Load ground-truth labels across all 5 banks
        gt_df = pd.read_csv(self.labels_path)
        unjoined_gt = gt_df[gt_df["bank_id"].isin(["BANK_D", "BANK_E"])]
        unjoined_mules = int((unjoined_gt["is_mule"] == 1).sum())
        total_gt_mules = int((gt_df["is_mule"] == 1).sum())

        # Unjoined bank accounts have 0 visibility in central relay -> probability = 0.0
        n_unjoined = len(unjoined_gt)
        y_unjoined = unjoined_gt["is_mule"].values.astype(int)
        p_unjoined = np.zeros(n_unjoined, dtype=float)

        y_all = np.concatenate([y_part, y_unjoined])
        p_all = np.concatenate([p_part, p_unjoined])
        all_banks_metrics = compute_metrics_dict(y_all, p_all)

        # 3. Scenario-Specific Leakage Slice
        leakage_mask = self.test_df["scenario_label"].str.contains("unjoined_leakage", na=False)
        leakage_count = int(leakage_mask.sum())
        leakage_pos = int(self.test_df.loc[leakage_mask, "is_mule"].sum()) if leakage_count > 0 else 0
        leakage_alerts = int((self.test_df.loc[leakage_mask, "prob_calibrated"] >= 0.35).sum()) if leakage_count > 0 else 0

        # Non-leakage slice
        non_leakage_mask = ~leakage_mask
        y_non_leak = self.test_df.loc[non_leakage_mask, "is_mule"].values.astype(int)
        p_non_leak = self.test_df.loc[non_leakage_mask, "prob_calibrated"].values.astype(float)
        non_leak_metrics = compute_metrics_dict(y_non_leak, p_non_leak)

        return {
            "participating_banks_only": {
                "banks": ["BANK_A", "BANK_B", "BANK_C"],
                "n_samples": part_metrics["n_samples"],
                "n_positives": part_metrics["n_positives"],
                "roc_auc": part_metrics["roc_auc"],
                "pr_auc": part_metrics["pr_auc"],
                "recall_priority": part_metrics["recall_priority"],
                "recall_review": part_metrics["recall_review"],
                "precision_priority": part_metrics["precision_priority"],
                "f1_priority": part_metrics["f1_priority"],
                "ece": part_metrics["ece"],
            },
            "network_wide_including_unjoined": {
                "banks": ["BANK_A", "BANK_B", "BANK_C", "BANK_D", "BANK_E"],
                "n_samples": all_banks_metrics["n_samples"],
                "n_positives": all_banks_metrics["n_positives"],
                "unjoined_mules_unobserved": unjoined_mules,
                "roc_auc": all_banks_metrics["roc_auc"],
                "pr_auc": all_banks_metrics["pr_auc"],
                "recall_priority": all_banks_metrics["recall_priority"],
                "recall_review": all_banks_metrics["recall_review"],
                "precision_priority": all_banks_metrics["precision_priority"],
                "f1_priority": all_banks_metrics["f1_priority"],
                "ece": all_banks_metrics["ece"],
                "systemic_recall_degradation": round(
                    part_metrics["recall_review"] - all_banks_metrics["recall_review"], 4
                ),
            },
            "leakage_scenario_analysis": {
                "unjoined_leakage_tokens": leakage_count,
                "unjoined_leakage_mules": leakage_pos,
                "unjoined_leakage_review_alerts": leakage_alerts,
                "non_leakage_roc_auc": non_leak_metrics["roc_auc"],
                "non_leakage_pr_auc": non_leak_metrics["pr_auc"],
            },
        }

    def run_evaluation(self, output_dir: str = "docs/generated/evaluation") -> Dict[str, Any]:
        """Execute full Pillar 1 evaluation and write JSON report."""
        os.makedirs(output_dir, exist_ok=True)

        test_results = self.evaluate_test_split(n_bootstraps=1000)
        unjoined_results = self.evaluate_unjoined_bank_impact()

        report_payload = {
            "evaluation_pillar": "Pillar 1: Detection Performance",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "model_version": getattr(self.model, "model_version", "1.0.0"),
            "test_split_metrics": test_results,
            "unjoined_bank_comparison": unjoined_results,
        }

        output_path = os.path.join(output_dir, "detection_metrics.json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report_payload, f, indent=2)

        return report_payload


if __name__ == "__main__":
    evaluator = DetectionEvaluator()
    results = evaluator.run_evaluation()
    print("Pillar 1: Detection Performance Evaluation Completed.")
    print(f"ROC-AUC: {results['test_split_metrics']['point_estimates']['roc_auc']}")
    print(f"PR-AUC:  {results['test_split_metrics']['point_estimates']['pr_auc']}")
    print(f"ECE:     {results['test_split_metrics']['point_estimates']['ece']}")
    print(f"Report saved to docs/generated/evaluation/detection_metrics.json")
