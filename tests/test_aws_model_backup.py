"""Test suite for Step 3: S3 Model Artifact Backup and Verified Restore.

Tests using moto mock S3:
1. Upload backs up baseline_lr.json, metadata.json, and latest.json with correct keys.
2. Restore recovers the model file when deleted locally and loads identical weights.
3. Corrupted remote model (tampered bytes in S3) is rejected by hash verification
   and does not overwrite local model or crash startup (clean local fallback).
"""

from __future__ import annotations

import json
import os
import shutil
import pytest
from moto import mock_aws
import boto3

from src.aws_sync import (
    AwsConfig,
    AwsSync,
    backup_model_artifact,
    restore_model_artifact,
)
from src.risk_service.baseline_model import RegularizedLogisticRegression
from src.risk_service.api import RiskServiceManager


@pytest.fixture
def mock_s3_model_env(tmp_path):
    """Sets up a temporary environment with a valid local model and mocked S3."""
    with mock_aws():
        bucket_name = "test-chakra-model-bucket"
        region = "ap-south-1"

        s3 = boto3.client("s3", region_name=region)
        s3.create_bucket(
            Bucket=bucket_name,
            CreateBucketConfiguration={"LocationConstraint": region},
        )

        model_dir = tmp_path / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = str(model_dir / "baseline_lr.json")

        # Copy existing valid model to temp location
        shutil.copy("data/models/baseline_lr.json", model_path)

        config = AwsConfig(
            enabled=True,
            region=region,
            s3_bucket=bucket_name,
            s3_prefix="chakra-dpi/",
            model_backup=True,
        )

        AwsSync.reset_instance()
        sync = AwsSync.get_instance(config=config)

        yield {
            "s3": s3,
            "bucket": bucket_name,
            "region": region,
            "model_path": model_path,
            "sync": sync,
            "tmp_path": tmp_path,
        }

        AwsSync.reset_instance()


def test_model_backup_to_s3(mock_s3_model_env):
    """Verify backup uploads baseline_lr.json, metadata.json, and latest.json pointer."""
    s3 = mock_s3_model_env["s3"]
    bucket = mock_s3_model_env["bucket"]
    model_path = mock_s3_model_env["model_path"]
    sync = mock_s3_model_env["sync"]

    success = backup_model_artifact(model_path=model_path, sync=sync)
    assert success is True

    # Verify keys exist in mock S3
    res = s3.list_objects_v2(Bucket=bucket, Prefix="chakra-dpi/models/")
    keys = [item["Key"] for item in res.get("Contents", [])]

    assert "chakra-dpi/models/1.0.0/baseline_lr.json" in keys
    assert "chakra-dpi/models/1.0.0/metadata.json" in keys
    assert "chakra-dpi/models/latest.json" in keys

    # Verify metadata contents
    meta_obj = s3.get_object(Bucket=bucket, Key="chakra-dpi/models/1.0.0/metadata.json")
    meta = json.loads(meta_obj["Body"].read().decode("utf-8"))
    assert meta["model_version"] == "1.0.0"
    assert len(meta["sha256"]) == 64
    assert meta["environment_marker"] == "SYNTHETIC"


def test_model_restore_on_missing_local(mock_s3_model_env):
    """Verify that deleting the local model file triggers verified restore from S3."""
    s3 = mock_s3_model_env["s3"]
    bucket = mock_s3_model_env["bucket"]
    model_path = mock_s3_model_env["model_path"]
    sync = mock_s3_model_env["sync"]

    # 1. First backup
    backup_model_artifact(model_path=model_path, sync=sync)

    # 2. Read original weights
    orig_model = RegularizedLogisticRegression.load(model_path)
    orig_intercept = orig_model.intercept_
    orig_coefs = list(orig_model.coef_)

    # 3. Delete local model
    os.remove(model_path)
    assert not os.path.exists(model_path)

    # 4. Restore
    restored = restore_model_artifact(model_path=model_path, sync=sync)
    assert restored is True
    assert os.path.exists(model_path)

    # 5. Load restored model and compare weights exactly
    restored_model = RegularizedLogisticRegression.load(model_path)
    assert restored_model.intercept_ == orig_intercept
    assert list(restored_model.coef_) == orig_coefs


def test_corrupted_remote_model_rejected(mock_s3_model_env):
    """Verify that tampered remote model bytes are rejected and not saved to disk."""
    s3 = mock_s3_model_env["s3"]
    bucket = mock_s3_model_env["bucket"]
    model_path = mock_s3_model_env["model_path"]
    sync = mock_s3_model_env["sync"]

    # 1. Backup valid model
    backup_model_artifact(model_path=model_path, sync=sync)

    # 2. Delete local model
    os.remove(model_path)

    # 3. Tamper with remote model bytes in S3 without updating latest.json sha256
    s3.put_object(
        Bucket=bucket,
        Key="chakra-dpi/models/1.0.0/baseline_lr.json",
        Body=b'{"model_type": "TamperedModel", "corrupted": true}',
    )

    # 4. Attempt restore
    restored = restore_model_artifact(model_path=model_path, sync=sync)
    # Must fail because actual sha256 != expected sha256
    assert restored is False
    assert not os.path.exists(model_path)


def test_risk_service_manager_startup_with_s3_restore(mock_s3_model_env):
    """Verify RiskServiceManager.initialize() restores model from S3 when local is missing."""
    model_path = mock_s3_model_env["model_path"]
    sync = mock_s3_model_env["sync"]

    # Backup then remove local
    backup_model_artifact(model_path=model_path, sync=sync)
    os.remove(model_path)

    mgr = RiskServiceManager(
        db_path=":memory:",
        model_path=model_path,
        simulation_cfg_path="configs/simulation_v1.yaml",
        features_cfg_path="configs/features_v1.yaml",
    )
    # Initializing should restore model from S3
    mgr.initialize()
    assert mgr.model is not None
    assert mgr.model.is_fitted is True
    assert os.path.exists(model_path)
