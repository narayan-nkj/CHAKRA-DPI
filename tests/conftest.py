"""Pytest fixtures and environment initialization for CHAKRA-DPI."""

import os
import subprocess
import pytest


@pytest.fixture(scope="session", autouse=True)
def ensure_splits_exist():
    """Ensure dataset splits (train/val/test .csv and .parquet) exist before running tests."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    splits_dir = os.path.join(repo_root, "data", "splits")
    train_csv = os.path.join(splits_dir, "train.csv")
    train_parquet = os.path.join(splits_dir, "train.parquet")

    if not os.path.exists(train_csv) or not os.path.exists(train_parquet):
        # Check if central risk relay db exists, otherwise initialize pipeline
        risk_relay_db = os.path.join(repo_root, "data", "central", "risk_relay.db")
        if not os.path.exists(risk_relay_db):
            subprocess.run(["python3", "src/init_dbs.py"], check=True, cwd=repo_root)
            subprocess.run(["python3", "src/simulator/scenarios.py", "--seed", "42"], check=True, cwd=repo_root)
            subprocess.run(["python3", "src/token_service/hsm_mock.py"], check=True, cwd=repo_root)

        from src.risk_service.dataset import run_dataset_pipeline
        run_dataset_pipeline(
            base_data_dir=os.path.join(repo_root, "data"),
            output_splits_dir=splits_dir,
            report_path=os.path.join(repo_root, "docs", "generated", "splits.md")
        )
