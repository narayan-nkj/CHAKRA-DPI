"""Temporal chronological train, validation, and test dataset splitting utility.

Ensures strict zero-leakage time-series boundaries across evaluation runs.
Exposes dataset building and split loading utilities.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd

from src.risk_service.dataset import (
    DatasetBuilder,
    DatasetRecord,
    extract_ring_id,
    run_dataset_pipeline,
)

__all__ = [
    "DatasetBuilder",
    "DatasetRecord",
    "extract_ring_id",
    "run_dataset_pipeline",
    "load_splits",
    "load_split_manifest",
    "verify_split_boundaries",
]


def load_splits(
    splits_dir: str = "data/splits",
    file_format: str = "csv"
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load train, val, and test partitions from disk.

    Args:
        splits_dir: Directory containing split files (defaults to data/splits).
        file_format: Either 'csv' or 'parquet'.

    Returns:
        Tuple of (train_df, val_df, test_df).
    """
    ext = file_format.lower().lstrip(".")
    train_path = os.path.join(splits_dir, f"train.{ext}")
    val_path = os.path.join(splits_dir, f"val.{ext}")
    test_path = os.path.join(splits_dir, f"test.{ext}")

    if not (os.path.exists(train_path) and os.path.exists(val_path) and os.path.exists(test_path)):
        raise FileNotFoundError(
            f"Missing split files in '{splits_dir}' for format '{ext}'. Expected {train_path}, {val_path}, {test_path}."
        )

    if ext == "parquet":
        train_df = pd.read_parquet(train_path)
        val_df = pd.read_parquet(val_path)
        test_df = pd.read_parquet(test_path)
    elif ext == "csv":
        train_df = pd.read_csv(train_path)
        val_df = pd.read_csv(val_path)
        test_df = pd.read_csv(test_path)
    else:
        raise ValueError(f"Unsupported file format: {file_format}. Use 'csv' or 'parquet'.")

    return train_df, val_df, test_df


def load_split_manifest(splits_dir: str = "data/splits") -> Dict[str, Any]:
    """Load and return the splits metadata manifest."""
    manifest_path = os.path.join(splits_dir, "manifest.json")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"Manifest not found at {manifest_path}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        return json.load(f)


def verify_split_boundaries(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    timestamp_col: str = "scoring_unix"
) -> Dict[str, Any]:
    """Verify temporal boundary invariants across splits: Train < Val < Test.

    Returns:
        Dictionary containing verified boundary timestamps and status.
    """
    if train_df.empty or val_df.empty or test_df.empty:
        raise ValueError("One or more partitions are empty.")

    train_max = float(train_df[timestamp_col].max())
    val_min = float(val_df[timestamp_col].min())
    val_max = float(val_df[timestamp_col].max())
    test_min = float(test_df[timestamp_col].min())
    test_max = float(test_df[timestamp_col].max())

    train_val_ok = train_max <= val_min
    val_test_ok = val_max <= test_min

    return {
        "valid": train_val_ok and val_test_ok,
        "train_max": train_max,
        "val_min": val_min,
        "val_max": val_max,
        "test_min": test_min,
        "test_max": test_max,
        "train_val_gap_sec": val_min - train_max,
        "val_test_gap_sec": test_min - val_max,
    }
