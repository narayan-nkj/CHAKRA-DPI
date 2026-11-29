"""Temporal chronological train, validation, and test dataset splitting utility.

Ensures strict zero-leakage time-series boundaries across evaluation runs.
Delegates to the DatasetBuilder implementation in src.risk_service.dataset.
"""

from __future__ import annotations
from typing import Any, Dict

from src.risk_service.dataset import (
    DatasetBuilder,
    run_dataset_pipeline,
)

__all__ = ["DatasetBuilder", "run_dataset_pipeline", "create_chronological_splits"]


def create_chronological_splits(
    base_data_dir: str = "data",
    output_splits_dir: str = "data/splits",
    report_path: str = "docs/generated/splits.md",
) -> Dict[str, Any]:
    """Execute chronological dataset splitting pipeline and return manifest."""
    return run_dataset_pipeline(
        base_data_dir=base_data_dir,
        output_splits_dir=output_splits_dir,
        report_path=report_path,
    )
