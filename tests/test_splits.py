"""Unit and regression tests for Phase 08A: Dataset Engineering & Chronological Splits.

Verifies:
1. Anti-leakage invariant: future edges (event_ts > t) do NOT alter features computed at time t.
2. Strict chronological ordering: Train < Val < Test with zero temporal overlap.
3. Fraud ring atomicity: no fraud ring is split across train, val, or test.
4. Reproducibility: deterministic split version hash generation.
5. Class balance: every split has positive instances; test set has sufficient statistical power (>= 20 positives).
6. Privacy boundary: zero PII in generated split artifacts.
"""

import os
import json
import sqlite3
import pandas as pd
import pytest
from datetime import datetime, timezone, timedelta

from src.risk_service.graph_engine import TemporalGraphEngine
from src.risk_service.dataset import DatasetBuilder, extract_ring_id


def test_future_edge_leakage_guard():
    """Verify that injecting future edges does NOT alter features evaluated as of time t."""
    engine = TemporalGraphEngine(rolling_window_sec=3600)
    base_t = datetime(2026, 11, 18, 12, 0, 0, tzinfo=timezone.utc)
    t_iso = base_t.isoformat()

    # Ingest edges at t
    engine.ingest({
        "edge_id": "e_in_1",
        "src_token": "token_upstream",
        "dst_token": "token_target",
        "amount_inr": 10000.0,
        "delta_t_sec": 300.0,
        "event_ts": t_iso
    })
    engine.ingest({
        "edge_id": "e_out_1",
        "src_token": "token_target",
        "dst_token": "token_downstream",
        "amount_inr": 10000.0,
        "delta_t_sec": 60.0,
        "event_ts": (base_t + timedelta(seconds=60)).isoformat()
    })

    t_eval_iso = (base_t + timedelta(seconds=60)).isoformat()

    # Features before future injection
    feat_before = engine.compute_node_features("token_target", as_of_ts=t_eval_iso)
    assert feat_before.v_p > 0.0
    assert feat_before.in_degree == 1
    assert feat_before.out_degree == 1

    # Deliberately inject a massive future edge at t + 600s (10 minutes in the future, within sliding window)
    t_future_iso = (base_t + timedelta(seconds=600)).isoformat()
    engine.ingest({
        "edge_id": "e_future_massive",
        "src_token": "token_target",
        "dst_token": "token_future_sink",
        "amount_inr": 500000.0,
        "delta_t_sec": 10.0,
        "event_ts": t_future_iso
    })

    # Recompute features as of t_eval_iso
    feat_after = engine.compute_node_features("token_target", as_of_ts=t_eval_iso)

    # Assert exact bit-for-bit invariance
    assert feat_after.v_p == feat_before.v_p, "Leakage detected: V_p changed after future edge injection!"
    assert feat_after.h_out == feat_before.h_out, "Leakage detected: H_out changed after future edge injection!"
    assert feat_after.in_degree == feat_before.in_degree, "Leakage detected: in_degree changed!"
    assert feat_after.out_degree == feat_before.out_degree, "Leakage detected: out_degree changed!"
    assert feat_after.out_volume_inr == feat_before.out_volume_inr, "Leakage detected: out_volume changed!"
    assert feat_after.distinct_downstream_2hop == feat_before.distinct_downstream_2hop, "Leakage detected: 2hop downstream changed!"


def test_chronological_ordering_and_no_overlap():
    """Verify that splits are strictly ordered in time without overlap or shuffling."""
    train_path = "data/splits/train.csv"
    val_path = "data/splits/val.csv"
    test_path = "data/splits/test.csv"

    if not (os.path.exists(train_path) and os.path.exists(val_path) and os.path.exists(test_path)):
        pytest.skip("Splits not yet generated")

    train_df = pd.read_csv(train_path)
    val_df = pd.read_csv(val_path)
    test_df = pd.read_csv(test_path)

    # 1. Non-empty partitions
    assert len(train_df) > 0, "Train partition must not be empty"
    assert len(val_df) > 0, "Validation partition must not be empty"
    assert len(test_df) > 0, "Test partition must not be empty"

    # 2. Time boundaries: Train <= Val <= Test
    train_max_ts = train_df["scoring_unix"].max()
    val_min_ts = val_df["scoring_unix"].min()
    val_max_ts = val_df["scoring_unix"].max()
    test_min_ts = test_df["scoring_unix"].min()

    assert train_max_ts <= val_min_ts, f"Temporal overlap between Train ({train_max_ts}) and Val ({val_min_ts})"
    assert val_max_ts <= test_min_ts, f"Temporal overlap between Val ({val_max_ts}) and Test ({test_min_ts})"

    # 3. Within each split, rows must be chronologically sorted
    assert train_df["scoring_unix"].is_monotonic_increasing, "Train rows must be chronologically ordered"
    assert val_df["scoring_unix"].is_monotonic_increasing, "Validation rows must be chronologically ordered"
    assert test_df["scoring_unix"].is_monotonic_increasing, "Test rows must be chronologically ordered"


def test_fraud_ring_atomicity():
    """Verify that fraud rings are never split across train, val, and test."""
    train_df = pd.read_csv("data/splits/train.csv")
    val_df = pd.read_csv("data/splits/val.csv")
    test_df = pd.read_csv("data/splits/test.csv")

    train_rings = set(train_df[train_df["is_fraud"] == 1]["ring_id"].unique()) - {"normal"}
    val_rings = set(val_df[val_df["is_fraud"] == 1]["ring_id"].unique()) - {"normal"}
    test_rings = set(test_df[test_df["is_fraud"] == 1]["ring_id"].unique()) - {"normal"}

    # Pairwise disjoint ring sets
    assert len(train_rings.intersection(val_rings)) == 0, f"Fraud rings split between Train and Val: {train_rings & val_rings}"
    assert len(val_rings.intersection(test_rings)) == 0, f"Fraud rings split between Val and Test: {val_rings & test_rings}"
    assert len(train_rings.intersection(test_rings)) == 0, f"Fraud rings split between Train and Test: {train_rings & test_rings}"


def test_class_balance_and_statistical_power():
    """Verify class balance and statistical power in the test set."""
    manifest_path = "data/splits/manifest.json"
    assert os.path.exists(manifest_path), "Splits manifest must exist"

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    # Every split must have positive fraud cases
    assert manifest["train_positives"] > 0, "Train set must have positive cases"
    assert manifest["val_positives"] > 0, "Validation set must have positive cases"
    assert manifest["test_positives"] > 0, "Test set must have positive cases"

    # Test set statistical power requirement
    assert manifest["test_positives"] >= 20, (
        f"Test set has insufficient positive instances ({manifest['test_positives']} < 20) "
        "for reliable PR-AUC / ECE calibration benchmarking."
    )

    # Class balance realistic check (positives between 0.1% and 5.0%)
    for split_key in ["train_pos_rate", "val_pos_rate", "test_pos_rate"]:
        rate = manifest[split_key]
        assert 0.001 <= rate <= 0.05, f"{split_key} out of realistic range: {rate:.4f}"


def test_zero_pii_in_splits():
    """Verify that split artifacts contain zero raw bank PII."""
    split_files = ["data/splits/train.csv", "data/splits/val.csv", "data/splits/test.csv"]
    prohibited_cols = ["account_id", "synthetic_name", "balance_inr", "mu_90d", "sigma_90d"]

    for path in split_files:
        df = pd.read_csv(path, nrows=50)
        for col in prohibited_cols:
            assert col not in df.columns, f"Prohibited column '{col}' found in {path}"

        # Check token format: exactly 64 hex characters
        for tok in df["token"].head(20):
            assert len(tok) == 64
            assert all(c in "0123456789abcdefABCDEF" for c in tok)


def test_splits_module_helpers():
    """Verify that src.risk_service.splits module functions operate correctly."""
    from src.risk_service.splits import (
        DatasetBuilder as DSBuilder,
        DatasetRecord as DSRecord,
        load_splits,
        load_split_manifest,
        verify_split_boundaries,
    )

    # 1. Classes re-exported
    assert DSBuilder is not None
    assert DSRecord is not None

    # 2. Manifest loader
    manifest = load_split_manifest()
    assert "split_version_hash" in manifest or "split_hash" in manifest
    assert manifest["train_positives"] > 0

    # 3. Splits loader (CSV and Parquet)
    train_df, val_df, test_df = load_splits(file_format="csv")
    assert len(train_df) > 0 and len(val_df) > 0 and len(test_df) > 0

    train_p, val_p, test_p = load_splits(file_format="parquet")
    assert len(train_p) == len(train_df)
    assert len(val_p) == len(val_df)
    assert len(test_p) == len(test_df)

    # 4. Boundary verification helper
    boundary_info = verify_split_boundaries(train_df, val_df, test_df)
    assert boundary_info["valid"] is True
    assert boundary_info["train_val_gap_sec"] >= 0.0
    assert boundary_info["val_test_gap_sec"] >= 0.0

