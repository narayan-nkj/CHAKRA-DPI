"""Test suite for Step 2: S3 Audit Receipt Archival and Chain Verification.

Tests using moto mock S3:
1. When AWS is enabled, appending a decision / notice enqueues and syncs a receipt to S3.
2. Receipts in S3 match the schema and contain strictly zero forbidden keys.
3. Tamper detection: mutating a receipt in S3 causes aws_verify_archive to fail with exit code 1.
4. Cross-verification against local SQLite ledger passes when untampered.
5. Strict Zero-PII check: scans every S3 receipt against raw accounts and synthetic customer names.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import pytest
from moto import mock_aws
import boto3

from src.aws_sync import (
    AwsConfig,
    AwsSync,
    ALLOWED_RECEIPT_KEYS,
)
from src.init_dbs import init_compliance_db
from src.compliance.audit_ledger import AuditLedger
from src.compliance.notice_engine import NoticeEngine
from scripts.aws_verify_archive import verify_s3_audit_chain

FORBIDDEN_KEY_SUBSTRINGS = [
    "reasoning",
    "statement",
    "body",
    "account",
    "name",
    "balance",
    "token",
    "prompt",
    "text",
]


@pytest.fixture
def mock_s3_env(tmp_path):
    """Sets up a temporary database and outbox with a mocked S3 bucket."""
    with mock_aws():
        bucket_name = "test-chakra-audit-bucket"
        region = "ap-south-1"

        s3 = boto3.client("s3", region_name=region)
        s3.create_bucket(
            Bucket=bucket_name,
            CreateBucketConfiguration={"LocationConstraint": region},
        )

        db_dir = tmp_path / "audit"
        db_dir.mkdir(parents=True, exist_ok=True)
        db_path = str(db_dir / "compliance_ledger.db")
        init_compliance_db(db_path)

        outbox_dir = str(tmp_path / "aws_outbox")

        config = AwsConfig(
            enabled=True,
            region=region,
            s3_bucket=bucket_name,
            s3_prefix="chakra-dpi/",
            upload_audit_receipts=True,
        )

        AwsSync.reset_instance()
        sync = AwsSync.get_instance(config=config)
        sync.outbox_dir = outbox_dir
        os.makedirs(outbox_dir, exist_ok=True)

        yield {
            "s3": s3,
            "bucket": bucket_name,
            "region": region,
            "db_path": db_path,
            "sync": sync,
            "tmp_path": tmp_path,
        }

        AwsSync.reset_instance()


def test_append_decision_and_notice_syncs_to_s3(mock_s3_env):
    """Verify appending a decision and generating a notice syncs valid receipts to S3."""
    db_path = mock_s3_env["db_path"]
    s3 = mock_s3_env["s3"]
    bucket = mock_s3_env["bucket"]
    sync = mock_s3_env["sync"]

    ledger = AuditLedger(db_path=db_path)
    engine = NoticeEngine(
        templates_dir="configs/notice_templates",
        db_path=db_path,
        ledger=ledger,
    )

    case_id = "CASE-2026-TEST-001"

    # 1. Append Decision
    ledger.append_decision(
        case_id=case_id,
        reviewer_id="REV_OFFICER_42",
        decision_type="REFER_BANK_LEA",
        officer_reasoning="High velocity pass-through with mule ring markers detected.",
        decided_at="2026-03-30T10:00:00Z",
    )

    # 2. Append Notice
    engine.generate_customer_notice(
        case_id=case_id,
        language="EN",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
        generated_at="2026-03-30T10:05:00Z",
    )

    # 3. Append SLA Transition
    ledger.append_sla_transition(
        case_id=case_id,
        new_status="BANK_REVIEW_COMPLETED",
        reason="Initial review finished within SLA",
        logged_at="2026-03-30T10:10:00Z",
    )

    # Drain any remaining outbox to mock S3
    sync.sync_outbox_now()

    # Check S3 objects
    prefix = f"chakra-dpi/audit/{case_id}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    contents = res.get("Contents", [])
    # 4 receipts: DECISION, SLA (auto clock init in notice), NOTICE, and SLA (status transition)
    assert len(contents) == 4, f"Expected 4 receipts, got {len(contents)}"

    # Verify chain with verification script
    code, report = verify_s3_audit_chain(
        case_id=case_id,
        bucket=bucket,
        region=mock_s3_env["region"],
        db_path=db_path,
        s3_client=s3,
    )
    assert code == 0, f"Verification failed:\n{report}"
    assert "VALID" in report
    assert "YES (matches" in report


def test_receipt_schema_and_zero_forbidden_keys(mock_s3_env):
    """Verify that every S3 audit receipt adheres strictly to schema with no forbidden keys."""
    db_path = mock_s3_env["db_path"]
    s3 = mock_s3_env["s3"]
    bucket = mock_s3_env["bucket"]
    sync = mock_s3_env["sync"]

    ledger = AuditLedger(db_path=db_path)
    case_id = "CASE-2026-TEST-002"

    ledger.append_decision(
        case_id=case_id,
        reviewer_id="REV_OFFICER_01",
        decision_type="REQUEST_CUSTOMER_EXPLANATION",
        officer_reasoning="Customer explanation needed for Rs 12000 inbound UPI transaction.",
        decided_at="2026-03-30T11:00:00Z",
    )

    sync.sync_outbox_now()

    prefix = f"chakra-dpi/audit/{case_id}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    contents = res.get("Contents", [])
    assert len(contents) == 1, f"Expected 1 receipt in S3, found {len(contents)}"

    key = contents[0]["Key"]
    obj = s3.get_object(Bucket=bucket, Key=key)
    receipt_data = json.loads(obj["Body"].read().decode("utf-8"))

    # Assert whitelist conformance
    for k in receipt_data.keys():
        assert k in ALLOWED_RECEIPT_KEYS, f"Receipt contains non-whitelisted key: {k}"

    # Assert zero forbidden key names (except notice_body_sha256 which is permitted)
    for k in receipt_data.keys():
        if k == "notice_body_sha256":
            continue
        for forbidden in FORBIDDEN_KEY_SUBSTRINGS:
            assert forbidden not in k.lower(), f"Forbidden substring '{forbidden}' found in key '{k}'"

    # Confirm officer reasoning text was stripped
    payload_str = json.dumps(receipt_data)
    assert "Customer explanation needed" not in payload_str
    assert "REV_OFFICER_01" not in payload_str


def test_tamper_detection_in_s3(mock_s3_env):
    """Verify that mutating a receipt in S3 fails verification with exit code 1."""
    db_path = mock_s3_env["db_path"]
    s3 = mock_s3_env["s3"]
    bucket = mock_s3_env["bucket"]
    sync = mock_s3_env["sync"]

    ledger = AuditLedger(db_path=db_path)
    case_id = "CASE-2026-TEST-003"

    ledger.append_decision(
        case_id=case_id,
        reviewer_id="REV_OFFICER_99",
        decision_type="NO_ACTION",
        officer_reasoning="False positive match.",
        decided_at="2026-03-30T12:00:00Z",
    )
    sync.sync_outbox_now()

    prefix = f"chakra-dpi/audit/{case_id}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    key = res["Contents"][0]["Key"]

    # Tamper with receipt in S3: change decision_type
    obj = s3.get_object(Bucket=bucket, Key=key)
    receipt = json.loads(obj["Body"].read().decode("utf-8"))
    receipt["decision_type"] = "REFER_BANK_LEA"  # Tampered!
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(receipt).encode("utf-8"),
    )

    code, report = verify_s3_audit_chain(
        case_id=case_id,
        bucket=bucket,
        region=mock_s3_env["region"],
        db_path=db_path,
        s3_client=s3,
    )
    assert code == 1, f"Tampered chain should exit with 1, got {code}:\n{report}"
    assert "Tamper detected" in report or "mismatch" in report


def test_strict_zero_pii_in_s3_receipts(mock_s3_env):
    """Scan all receipts in S3 to ensure zero raw accounts or synthetic citizen names appear."""
    db_path = mock_s3_env["db_path"]
    s3 = mock_s3_env["s3"]
    bucket = mock_s3_env["bucket"]
    sync = mock_s3_env["sync"]

    ledger = AuditLedger(db_path=db_path)
    engine = NoticeEngine(
        templates_dir="configs/notice_templates",
        db_path=db_path,
        ledger=ledger,
    )

    case_id = "CASE-2026-TEST-004"
    # Issue notice with full lien math
    engine.generate_customer_notice(
        case_id=case_id,
        language="HI",
        total_balance_inr=85000.0,
        disputed_lien_inr=2500.0,
    )
    sync.sync_outbox_now()

    # Query all receipts in bucket
    res = s3.list_objects_v2(Bucket=bucket)
    for item in res.get("Contents", []):
        obj = s3.get_object(Bucket=bucket, Key=item["Key"])
        content_text = obj["Body"].read().decode("utf-8")

        # Must not contain raw account patterns
        assert "ACC_BANK_" not in content_text
        assert "AARAV" not in content_text
        assert "PRIYA" not in content_text
        assert "85000" not in content_text
        assert "2500" not in content_text
        # Must not contain Hindi notice body text
        assert "चेतावनी" not in content_text
