"""Baseline risk scoring models: rule heuristics and regularized Logistic Regression.

Implements Guide Day 12 / PRD Section 5.2:
1. Rule Baseline (HeuristicRuleBaseline):
   - Fast, transparent threshold-based heuristic baseline.
   - Predicts fraud likelihood from V_p, Z_dormancy, and M_local.
2. Regularized Logistic Regression (RegularizedLogisticRegression):
   - Standardized L2-regularized logistic regression trained strictly on TRAIN split.
   - Enforces the domain sign convention: M_local lowers risk (w_m_local <= 0),
     while velocity and dormancy spike increase risk (w_v_p >= 0, w_z_dormancy >= 0).
   - Numerically stable loss and analytical gradient with L-BFGS-B bound constraints.
   - JSON serialization for reproducible deployment.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import scipy.optimize as opt
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

CORE_FEATURES: List[str] = ["v_p", "h_out", "z_dormancy", "m_local"]


class HeuristicRuleBaseline:
    """Heuristic rule-based baseline scoring model for fraud detection.

    Implements simple, transparent operational rules based on PRD Pillar 2:
    - High pass-through velocity (V_p)
    - Sudden dormancy-to-spike ratio (Z_dormancy)
    - Absence of merchant protection (low M_local)
    """

    def __init__(
        self,
        v_p_threshold: float = 0.10,
        z_dormancy_threshold: float = 15.0,
        m_local_threshold: float = 0.40,
        priority_threshold: float = 0.85,
        review_threshold: float = 0.35,
    ) -> None:
        self.v_p_threshold = v_p_threshold
        self.z_dormancy_threshold = z_dormancy_threshold
        self.m_local_threshold = m_local_threshold
        self.priority_threshold = priority_threshold
        self.review_threshold = review_threshold

    def compute_heuristic_score(
        self, v_p: float, h_out: float, z_dormancy: float, m_local: float
    ) -> float:
        """Compute continuous heuristic score s in [0.0, 1.0]."""
        # Velocity component: 0 to 0.45
        s_vp = min(0.45, max(0.0, v_p * 0.9))

        # Dormancy spike component: 0 to 0.45
        s_z = min(0.45, max(0.0, (z_dormancy / 50.0) * 0.45))

        # Entropy fan-out component: 0 to 0.10
        s_h = min(0.10, max(0.0, (h_out / 4.0) * 0.10))

        # Raw fraud risk before protection
        raw_risk = s_vp + s_z + s_h

        # Merchant discount: high m_local significantly depresses risk
        merchant_discount = max(0.0, (m_local - 0.20) * 0.60)
        final_score = max(0.001, min(0.999, raw_risk - merchant_discount))

        return float(round(final_score, 4))

    def predict_proba(self, X: Union[np.ndarray, pd.DataFrame]) -> np.ndarray:
        """Predict class probabilities [P(y=0), P(y=1)]."""
        if isinstance(X, pd.DataFrame):
            X_arr = X[CORE_FEATURES].values
        else:
            X_arr = np.asarray(X, dtype=np.float64)

        n_samples = X_arr.shape[0]
        scores = np.zeros(n_samples, dtype=np.float64)

        for i in range(n_samples):
            row = X_arr[i]
            scores[i] = self.compute_heuristic_score(
                v_p=float(row[0]),
                h_out=float(row[1]),
                z_dormancy=float(row[2]),
                m_local=float(row[3]),
            )

        return np.column_stack([1.0 - scores, scores])

    def predict(
        self, X: Union[np.ndarray, pd.DataFrame], threshold: float = 0.35
    ) -> np.ndarray:
        """Predict binary fraud labels."""
        proba = self.predict_proba(X)[:, 1]
        return (proba >= threshold).astype(int)


class RegularizedLogisticRegression:
    """L2-regularized Logistic Regression with domain sign constraints.

    PRD Section 5.2 Model Formulation:
      p(u) = sigma(b + w_1 * V_p + w_2 * H_out + w_3 * Z_dormancy - w_4 * M_local)

    Sign Convention:
      w_m_local <= 0.0 (M_local strictly lowers fraud risk).
      w_v_p >= 0.0 (velocity increases fraud risk).
      w_z_dormancy >= 0.0 (dormancy spike increases fraud risk).
    """

    def __init__(
        self,
        features: Optional[List[str]] = None,
        alpha: float = 0.10,
        class_weight: Optional[str] = "balanced",
        enforce_sign_convention: bool = True,
    ) -> None:
        self.features = features or list(CORE_FEATURES)
        self.alpha = float(alpha)
        self.class_weight = class_weight
        self.enforce_sign_convention = enforce_sign_convention

        # Fitted attributes
        self.is_fitted: bool = False
        self.intercept_: float = 0.0
        self.coef_: np.ndarray = np.zeros(len(self.features), dtype=np.float64)
        self.means_: np.ndarray = np.zeros(len(self.features), dtype=np.float64)
        self.stds_: np.ndarray = np.ones(len(self.features), dtype=np.float64)
        self.training_meta_: Dict[str, Any] = {}

    def _standardize(self, X: np.ndarray, fit: bool = False) -> np.ndarray:
        """Apply z-score standardization strictly using training statistics."""
        X_arr = np.ascontiguousarray(X, dtype=np.float64)
        if fit:
            self.means_ = np.mean(X_arr, axis=0)
            self.stds_ = np.std(X_arr, axis=0)
            # Avoid division by zero for constant features
            self.stds_[self.stds_ < 1e-8] = 1.0

        return (X_arr - self.means_) / self.stds_

    def fit(
        self,
        X: Union[np.ndarray, pd.DataFrame],
        y: Union[np.ndarray, pd.Series],
    ) -> "RegularizedLogisticRegression":
        """Fit regularized logistic regression on training dataset."""
        if isinstance(X, pd.DataFrame):
            X_raw = X[self.features].values
        else:
            X_raw = np.asarray(X, dtype=np.float64)

        if isinstance(y, pd.Series):
            y_arr = y.values.astype(np.float64)
        else:
            y_arr = np.asarray(y, dtype=np.float64)

        n_samples, n_features = X_raw.shape
        if n_features != len(self.features):
            raise ValueError(
                f"Feature dimension mismatch: expected {len(self.features)}, got {n_features}"
            )

        # Standardize features using strictly training statistics
        X_norm = self._standardize(X_raw, fit=True)

        # Compute sample weights
        n_pos = float(np.sum(y_arr == 1.0))
        n_neg = float(n_samples - n_pos)

        if self.class_weight == "balanced" and n_pos > 0 and n_neg > 0:
            w_pos = n_samples / (2.0 * n_pos)
            w_neg = n_samples / (2.0 * n_neg)
            sample_weights = np.where(y_arr == 1.0, w_pos, w_neg)
        else:
            sample_weights = np.ones(n_samples, dtype=np.float64)

        # Objective and Gradient functions (numerically stable)
        alpha = self.alpha

        def loss_func(params: np.ndarray) -> float:
            b = params[0]
            w = params[1:]
            z = np.clip(b + np.dot(X_norm, w), -25.0, 25.0)
            # Stable cross-entropy loss:
            # y=1: log(1 + exp(-z)), y=0: log(1 + exp(z))
            loss_val = np.where(y_arr == 1.0, np.log1p(np.exp(-z)), np.log1p(np.exp(z)))
            weighted_nll = np.mean(sample_weights * loss_val)
            l2_reg = 0.5 * alpha * np.sum(w**2)
            return float(weighted_nll + l2_reg)

        def grad_func(params: np.ndarray) -> np.ndarray:
            b = params[0]
            w = params[1:]
            z = np.clip(b + np.dot(X_norm, w), -25.0, 25.0)
            sig = 1.0 / (1.0 + np.exp(-z))
            diff = sample_weights * (sig - y_arr)
            grad_b = float(np.mean(diff))
            grad_w = np.dot(X_norm.T, diff) / float(n_samples) + alpha * w
            return np.concatenate([[grad_b], grad_w])

        # Define optimization parameter bounds for sign convention
        # params layout: [intercept, w_v_p, w_h_out, w_z_dormancy, w_m_local]
        if self.enforce_sign_convention:
            bounds: List[Tuple[Optional[float], Optional[float]]] = [(None, None)]
            for feat in self.features:
                if feat == "m_local":
                    bounds.append((None, 0.0))  # M_local strictly lowers risk (w <= 0)
                elif feat in ("v_p", "z_dormancy"):
                    bounds.append((0.0, None))  # Velocity & spike increase risk (w >= 0)
                else:
                    bounds.append((None, None))
        else:
            bounds = [(None, None) for _ in range(n_features + 1)]

        # Initial point based on empirical log-odds
        base_rate = max(1e-4, min(1.0 - 1e-4, float(np.mean(y_arr))))
        init_params = np.zeros(n_features + 1, dtype=np.float64)
        init_params[0] = np.log(base_rate / (1.0 - base_rate))

        # Solve bounded optimization via L-BFGS-B
        res = opt.minimize(
            loss_func,
            init_params,
            method="L-BFGS-B",
            jac=grad_func,
            bounds=bounds,
            options={"maxiter": 1000, "ftol": 1e-9},
        )

        self.intercept_ = float(res.x[0])
        self.coef_ = np.ascontiguousarray(res.x[1:], dtype=np.float64)

        # Enforce exact bounds explicitly (preventing epsilon numeric leakage)
        if self.enforce_sign_convention:
            for idx, feat in enumerate(self.features):
                if feat == "m_local" and self.coef_[idx] > 0.0:
                    self.coef_[idx] = 0.0
                elif feat in ("v_p", "z_dormancy") and self.coef_[idx] < 0.0:
                    self.coef_[idx] = 0.0

        self.is_fitted = True
        self.training_meta_ = {
            "n_samples": n_samples,
            "n_positives": int(n_pos),
            "class_weight": self.class_weight,
            "alpha": self.alpha,
            "success": bool(res.success),
            "nit": int(res.nit),
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }

        return self

    def decision_function(self, X: Union[np.ndarray, pd.DataFrame]) -> np.ndarray:
        """Compute linear logits z = b + w^T x_norm."""
        if not self.is_fitted:
            raise RuntimeError("Model is not fitted. Call fit() before decision_function().")

        if isinstance(X, pd.DataFrame):
            X_raw = X[self.features].values
        else:
            X_raw = np.asarray(X, dtype=np.float64)

        X_norm = (X_raw - self.means_) / self.stds_
        logits = self.intercept_ + np.dot(X_norm, self.coef_)
        return np.ascontiguousarray(logits, dtype=np.float64)

    def predict_proba(self, X: Union[np.ndarray, pd.DataFrame]) -> np.ndarray:
        """Compute predicted class probabilities [P(y=0), P(y=1)]."""
        logits = self.decision_function(X)
        clipped_logits = np.clip(logits, -25.0, 25.0)
        p1 = 1.0 / (1.0 + np.exp(-clipped_logits))
        p0 = 1.0 - p1
        return np.column_stack([p0, p1])

    def predict(
        self, X: Union[np.ndarray, pd.DataFrame], threshold: float = 0.35
    ) -> np.ndarray:
        """Predict binary fraud classification at advisory threshold."""
        proba = self.predict_proba(X)[:, 1]
        return (proba >= threshold).astype(int)

    def save(self, filepath: str) -> None:
        """Serialize model weights, scaler statistics, and metadata to JSON."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save an unfitted model.")

        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        payload = {
            "model_type": "RegularizedLogisticRegression",
            "model_version": "1.0.0",
            "features": self.features,
            "intercept": self.intercept_,
            "coefficients": {
                feat: float(self.coef_[i]) for i, feat in enumerate(self.features)
            },
            "scaler": {
                "means": {feat: float(self.means_[i]) for i, feat in enumerate(self.features)},
                "stds": {feat: float(self.stds_[i]) for i, feat in enumerate(self.features)},
            },
            "enforce_sign_convention": self.enforce_sign_convention,
            "alpha": self.alpha,
            "training_meta": self.training_meta_,
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    @classmethod
    def load(cls, filepath: str) -> "RegularizedLogisticRegression":
        """Load serialized model from JSON."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        features = data["features"]
        model = cls(
            features=features,
            alpha=data.get("alpha", 0.10),
            enforce_sign_convention=data.get("enforce_sign_convention", True),
        )
        model.intercept_ = float(data["intercept"])
        model.coef_ = np.array([data["coefficients"][feat] for feat in features], dtype=np.float64)
        model.means_ = np.array([data["scaler"]["means"][feat] for feat in features], dtype=np.float64)
        model.stds_ = np.array([data["scaler"]["stds"][feat] for feat in features], dtype=np.float64)
        model.training_meta_ = data.get("training_meta", {})
        model.is_fitted = True

        return model


def compute_confusion_matrix(
    y_true: Union[np.ndarray, pd.Series, List[int]],
    y_pred: Union[np.ndarray, pd.Series, List[int]],
) -> Dict[str, int]:
    """Compute basic confusion matrix counts: TP, FP, TN, FN."""
    yt = np.asarray(y_true, dtype=int)
    yp = np.asarray(y_pred, dtype=int)

    tn = int(np.sum((yt == 0) & (yp == 0)))
    fp = int(np.sum((yt == 0) & (yp == 1)))
    fn = int(np.sum((yt == 1) & (yp == 0)))
    tp = int(np.sum((yt == 1) & (yp == 1)))

    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def evaluate_threshold_analysis(
    y_true: Union[np.ndarray, pd.Series, List[int]],
    probabilities: Union[np.ndarray, pd.Series, List[float]],
    thresholds: Optional[List[float]] = None,
) -> List[Dict[str, Any]]:
    """Evaluate precision, recall, F1, and confusion matrix across multiple decision thresholds."""
    yt = np.asarray(y_true, dtype=int)
    probs = np.asarray(probabilities, dtype=np.float64)

    if thresholds is None:
        thresholds = [0.10, 0.20, 0.35, 0.50, 0.70, 0.85]

    results = []
    for th in thresholds:
        yp = (probs >= th).astype(int)
        cm = compute_confusion_matrix(yt, yp)
        prec = float(round(precision_score(yt, yp, zero_division=0), 4))
        rec = float(round(recall_score(yt, yp, zero_division=0), 4))
        f1 = float(round(f1_score(yt, yp, zero_division=0), 4))

        results.append({
            "threshold": float(th),
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "tp": cm["tp"],
            "fp": cm["fp"],
            "tn": cm["tn"],
            "fn": cm["fn"],
        })

    return results


def evaluate_model(
    model: Union[HeuristicRuleBaseline, RegularizedLogisticRegression],
    X: Union[np.ndarray, pd.DataFrame],
    y: Union[np.ndarray, pd.Series],
    threshold: float = 0.35,
) -> Dict[str, float]:
    """Compute comprehensive performance metrics for a scoring model."""
    if isinstance(y, pd.Series):
        y_true = y.values.astype(int)
    else:
        y_true = np.asarray(y, dtype=int)

    prob = model.predict_proba(X)[:, 1]
    pred = (prob >= threshold).astype(int)

    metrics: Dict[str, float] = {}

    # Standard metrics
    metrics["brier_score"] = float(round(brier_score_loss(y_true, prob), 6))
    metrics["precision"] = float(round(precision_score(y_true, pred, zero_division=0), 4))
    metrics["recall"] = float(round(recall_score(y_true, pred, zero_division=0), 4))
    metrics["f1"] = float(round(f1_score(y_true, pred, zero_division=0), 4))

    # Confusion matrix counts
    cm = compute_confusion_matrix(y_true, pred)
    metrics["tp"] = float(cm["tp"])
    metrics["fp"] = float(cm["fp"])
    metrics["tn"] = float(cm["tn"])
    metrics["fn"] = float(cm["fn"])

    # ROC-AUC & PR-AUC if both classes present
    if len(np.unique(y_true)) > 1:
        metrics["roc_auc"] = float(round(roc_auc_score(y_true, prob), 4))
        metrics["pr_auc"] = float(round(average_precision_score(y_true, prob), 4))
    else:
        metrics["roc_auc"] = 0.5
        metrics["pr_auc"] = float(np.mean(y_true))

    return metrics


def train_baseline_pipeline(
    splits_dir: str = "data/splits",
    output_model_path: str = "data/models/baseline_lr.json",
) -> Dict[str, Any]:
    """Train regularized logistic regression and rule baseline on TRAIN split."""
    train_path = os.path.join(splits_dir, "train.parquet")
    val_path = os.path.join(splits_dir, "val.parquet")
    test_path = os.path.join(splits_dir, "test.parquet")

    train_df = pd.read_parquet(train_path)
    val_df = pd.read_parquet(val_path)
    test_df = pd.read_parquet(test_path)

    # 1. Rule Baseline
    rule_model = HeuristicRuleBaseline()

    # 2. Regularized Logistic Regression (enforces M_local <= 0)
    lr_model = RegularizedLogisticRegression(
        features=CORE_FEATURES,
        alpha=0.10,
        class_weight="balanced",
        enforce_sign_convention=True,
    )
    lr_model.fit(train_df[CORE_FEATURES], train_df["is_fraud"])
    lr_model.save(output_model_path)

    # 3. Evaluate across splits
    results: Dict[str, Any] = {
        "rule_baseline": {
            "train": evaluate_model(rule_model, train_df, train_df["is_fraud"]),
            "val": evaluate_model(rule_model, val_df, val_df["is_fraud"]),
            "test": evaluate_model(rule_model, test_df, test_df["is_fraud"]),
        },
        "logistic_regression": {
            "train": evaluate_model(lr_model, train_df, train_df["is_fraud"]),
            "val": evaluate_model(lr_model, val_df, val_df["is_fraud"]),
            "test": evaluate_model(lr_model, test_df, test_df["is_fraud"]),
            "weights": {
                feat: float(lr_model.coef_[i]) for i, feat in enumerate(CORE_FEATURES)
            },
            "intercept": float(lr_model.intercept_),
        },
    }

    return results


if __name__ == "__main__":
    res = train_baseline_pipeline()
    print("Baseline Training Completed Successfully:")
    print(json.dumps(res, indent=2))
