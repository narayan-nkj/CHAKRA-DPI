"""Tests for src/aws_sync.py (cr12 Step 1)."""

import json
import os
import shutil
from unittest import mock
import pytest
from moto import mock_aws
import boto3

from src.aws_sync import (
    ALLOWED_RECEIPT_KEYS,
    AwsConfig,
    AwsSync,
    load_aws_config,
    sanitize_error_message,
)


@pytest.fixture(autouse=True)
def clean_aws_env():
    """Ensure clean AWS environment for tests."""
    with mock.patch.dict(
        os.environ,
        {
            "AWS_ACCESS_KEY_ID": "testing",
            "AWS_SECRET_ACCESS_KEY": "testing",
            "AWS_SECURITY_TOKEN": "testing",
            "AWS_SESSION_TOKEN": "testing",
            "AWS_DEFAULT_REGION": "ap-south-1",
            "AWS_REGION": "ap-south-1",
        },
    ):
        AwsSync.reset_instance()
        outbox_test = "data/aws_outbox_test"
        if os.path.exists(outbox_test):
            shutil.rmtree(outbox_test)
        yield
        AwsSync.reset_instance()
        if os.path.exists(outbox_test):
            shutil.rmtree(outbox_test)


def test_load_aws_config_defaults_and_env_overrides():
    cfg = load_aws_config()
    assert cfg.enabled is False
    assert cfg.region == "ap-south-1"

    with mock.patch.dict(
        os.environ,
        {
            "CHAKRA_AWS_ENABLED": "true",
            "CHAKRA_S3_BUCKET": "my-chakra-bucket",
            "CHAKRA_KMS_KEY_ID": "arn:aws:kms:ap-south-1:123456789012:key/test-key",
            "AWS_REGION": "ap-south-1",
        },
    ):
        cfg_override = load_aws_config()
        assert cfg_override.enabled is True
        assert cfg_override.s3_bucket == "my-chakra-bucket"
        assert "test-key" in cfg_override.kms_key_id


def test_sanitize_error_message_redacts_credentials():
    raw_error = "AccessDenied: Key AKIAIOSFODNN7EXAMPLE and secret wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY failed"
    sanitized = sanitize_error_message(raw_error)
    assert "AKIA" not in sanitized
    assert "wJalrXUtnFEMI" not in sanitized
    assert "[REDACTED_KEY]" in sanitized or "[REDACTED]" in sanitized


def test_enqueue_receipt_enforces_privacy_whitelist(tmp_path):
    outbox = str(tmp_path / "outbox")
    sync = AwsSync(config=AwsConfig(enabled=False), outbox_dir=outbox)

    test_receipt = {
        "case_id": "SYN-0042",
        "chain_index": 1,
        "row_hash": "a" * 64,
        "event_type": "DECISION",
        "decision_type": "REFER_BANK_LEA",
        # FORBIDDEN KEYS - MUST BE STRIPPED
        "account_id": "ACC_BANK_A_0001",
        "customer_name": "Debabrata Ghosh",
        "officer_notes": "Suspicious rapid layering",
        "raw_balance": 85000.0,
    }

    rcpt_id = sync.enqueue_receipt(test_receipt)
    assert os.path.exists(os.path.join(outbox, f"{rcpt_id}.json"))

    with open(os.path.join(outbox, f"{rcpt_id}.json"), "r", encoding="utf-8") as f:
        saved = json.load(f)

    # Allowed keys present
    assert saved["case_id"] == "SYN-0042"
    assert saved["decision_type"] == "REFER_BANK_LEA"
    assert saved["environment_marker"] == "SYNTHETIC"

    # Forbidden keys strictly absent
    assert "account_id" not in saved
    assert "customer_name" not in saved
    assert "officer_notes" not in saved
    assert "raw_balance" not in saved

    for k in saved.keys():
        assert k in ALLOWED_RECEIPT_KEYS


@mock_aws
def test_outbox_drain_sync_to_mock_s3(tmp_path):
    outbox = str(tmp_path / "outbox")
    bucket = "chakra-test-audit-bucket"
    region = "ap-south-1"

    # Setup mock S3
    s3 = boto3.client("s3", region_name=region)
    s3.create_bucket(
        Bucket=bucket,
        CreateBucketConfiguration={"LocationConstraint": region},
    )

    cfg = AwsConfig(
        enabled=True,
        s3_bucket=bucket,
        region=region,
        s3_prefix="test-prefix/",
    )
    sync = AwsSync(config=cfg, outbox_dir=outbox)

    assert sync.is_reachable() is True
    status = sync.get_status()
    assert status.mode == "CONNECTED"
    assert status.pending_outbox_count == 0

    # Enqueue a receipt with auto-drain disabled initially to test manual drain
    sync.config.enabled = False
    sync.enqueue_receipt({
        "case_id": "SYN-0042",
        "chain_index": 1,
        "row_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "event_type": "DECISION",
        "decision_type": "REFER_BANK_LEA",
    })

    assert sync.get_pending_outbox_count() == 1

    # Enable and execute synchronous drain
    sync.config.enabled = True
    synced_count = sync.sync_outbox_now()
    assert synced_count == 1
    assert sync.get_pending_outbox_count() == 0

    # Verify object in S3
    expected_key = "test-prefix/audit/SYN-0042/00000001-e3b0c44298fc.json"
    resp = s3.get_object(Bucket=bucket, Key=expected_key)
    body = json.loads(resp["Body"].read().decode("utf-8"))
    assert body["case_id"] == "SYN-0042"
    assert body["row_hash"].startswith("e3b0c44298fc")

    # Verify latest pointer
    latest_resp = s3.get_object(Bucket=bucket, Key="test-prefix/audit/latest.json")
    latest = json.loads(latest_resp["Body"].read().decode("utf-8"))
    assert latest["latest_case_id"] == "SYN-0042"
