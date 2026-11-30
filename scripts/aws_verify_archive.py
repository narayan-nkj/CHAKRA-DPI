#!/usr/bin/env python3
"""CHAKRA-DPI — S3 Cloud Audit Receipt Hash Chain Verifier.

Audits and cryptographically verifies the tamper-evident hash chain of
audit receipts stored in Amazon S3 for a given case ID, and optionally
cross-references with the local SQLite compliance_ledger.db.

Exit codes:
  0 - Valid cryptographic chain and matches local ledger (or local not found).
  1 - Tamper detected, broken chain, missing receipts, or ledger mismatch.
  2 - AWS unreachable, credentials missing, or configuration error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.aws_sync import AwsConfig, load_aws_config, sanitize_error_message

GENESIS_HASH = "0" * 64


def canonical_json(data: Dict[str, Any]) -> str:
    """Format dictionary into canonical JSON: sorted keys, compact separators, UTF-8."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_row_hash(prev_hash: str, payload_dict: Dict[str, Any]) -> str:
    """Compute row hash = SHA256(prev_hash || payload_json)."""
    payload_str = canonical_json(payload_dict)
    combined = prev_hash + payload_str
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def check_object_lock(s3_client: Any, bucket: str) -> str:
    """Query S3 Object Lock configuration honestly."""
    try:
        resp = s3_client.get_object_lock_configuration(Bucket=bucket)
        config = resp.get("ObjectLockConfiguration", {})
        status = config.get("ObjectLockEnabled", "Disabled")
        if status == "Enabled":
            rule = config.get("Rule", {}).get("DefaultRetention", {})
            mode = rule.get("Mode", "COMPLIANCE")
            days = rule.get("Days", "unspecified")
            return f"ENABLED ({mode} mode, {days} days default retention)"
        return "DISABLED (bucket versioning only)"
    except Exception:
        return "NOT CONFIGURED / DISABLED (bucket versioning only)"


def verify_s3_audit_chain(
    case_id: str,
    bucket: Optional[str] = None,
    region: Optional[str] = None,
    prefix: Optional[str] = None,
    db_path: str = "data/audit/compliance_ledger.db",
    s3_client: Optional[Any] = None,
) -> Tuple[int, str]:
    """Verify S3 audit receipt chain for a given case.

    Returns (exit_code, report_summary).
    """
    cfg = load_aws_config()
    actual_bucket = bucket or cfg.s3_bucket
    actual_region = region or cfg.region
    actual_prefix = prefix or cfg.s3_prefix
    if not actual_prefix.endswith("/"):
        actual_prefix = f"{actual_prefix}/"

    if not actual_bucket:
        return 2, "[ERROR] S3 bucket is not configured. Provide --bucket or set CHAKRA_S3_BUCKET."

    if s3_client is None:
        try:
            import boto3
            from botocore.config import Config

            b_cfg = Config(
                connect_timeout=cfg.connect_timeout_sec,
                read_timeout=cfg.read_timeout_sec,
                retries={"max_attempts": cfg.max_attempts},
            )
            s3_client = boto3.client("s3", region_name=actual_region, config=b_cfg)
            # Ping bucket
            s3_client.head_bucket(Bucket=actual_bucket)
        except Exception as exc:
            sanitized = sanitize_error_message(exc)
            return 2, f"[ERROR] AWS S3 unreachable: {sanitized}"

    object_lock_status = check_object_lock(s3_client, actual_bucket)

    case_prefix = f"{actual_prefix}audit/{case_id}/"

    # List all objects under prefix
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        receipt_keys: List[str] = []
        for page in paginator.paginate(Bucket=actual_bucket, Prefix=case_prefix):
            for item in page.get("Contents", []):
                key = item.get("Key", "")
                if key.endswith(".json"):
                    receipt_keys.append(key)
    except Exception as exc:
        sanitized = sanitize_error_message(exc)
        return 2, f"[ERROR] Failed to list receipts from S3: {sanitized}"

    if not receipt_keys:
        return (
            1,
            f"[FAIL] Missing receipts: No audit receipts found in S3 bucket '{actual_bucket}' "
            f"under prefix '{case_prefix}'.",
        )

    # Download each receipt
    receipts: List[Dict[str, Any]] = []
    for key in sorted(receipt_keys):
        try:
            resp = s3_client.get_object(Bucket=actual_bucket, Key=key)
            data = json.loads(resp["Body"].read().decode("utf-8"))
            receipts.append(data)
        except Exception as exc:
            sanitized = sanitize_error_message(exc)
            return 1, f"[FAIL] Failed to retrieve or parse receipt {key}: {sanitized}"

    # Sort receipts by chain_index
    receipts.sort(key=lambda r: int(r.get("chain_index", 0)))

    # Cryptographic Hash Chain Verification
    errors: List[str] = []
    expected_prev = GENESIS_HASH
    details: List[str] = []

    for idx, r in enumerate(receipts):
        actual_index = r.get("chain_index")
        actual_prev = str(r.get("prev_hash", ""))
        actual_hash = str(r.get("row_hash", ""))
        event_type = str(r.get("event_type", "UNKNOWN"))

        # 1. Index continuity
        if actual_index != idx:
            errors.append(f"Chain index gap: expected index {idx}, found {actual_index}")

        # 2. Linkage to prior receipt
        if actual_prev != expected_prev:
            errors.append(
                f"Broken linkage at index {idx}: expected prev_hash '{expected_prev[:12]}...', "
                f"got '{actual_prev[:12]}...'"
            )

        # 3. Payload integrity recomputation
        payload_without_hash = {k: v for k, v in r.items() if k != "row_hash"}
        computed_hash = compute_row_hash(actual_prev, payload_without_hash)
        if computed_hash != actual_hash:
            errors.append(
                f"Tamper detected at index {idx}: computed '{computed_hash[:12]}...', "
                f"stored '{actual_hash[:12]}...'"
            )

        status_marker = "OK" if not errors else "FAIL"
        details.append(f"  [{idx:02d}] {event_type:<10} - row_hash: {actual_hash[:16]}... ({status_marker})")
        expected_prev = actual_hash

    # Cross-reference with local SQLite compliance_ledger.db
    local_match_status = "LOCAL_NOT_FOUND"
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='audit_receipts';"
            )
            if cur.fetchone():
                cur.execute(
                    "SELECT chain_index, row_hash FROM audit_receipts WHERE case_id=? ORDER BY chain_index ASC;",
                    (case_id,),
                )
                local_rows = cur.fetchall()
                if len(local_rows) != len(receipts):
                    errors.append(
                        f"Ledger mismatch: Local ledger has {len(local_rows)} receipts, "
                        f"S3 has {len(receipts)}"
                    )
                    local_match_status = "NO (count mismatch)"
                else:
                    mismatches = 0
                    for l_row, r_dict in zip(local_rows, receipts):
                        if str(l_row["row_hash"]) != str(r_dict.get("row_hash")):
                            mismatches += 1
                    if mismatches > 0:
                        errors.append(f"Ledger mismatch: {mismatches} receipts have differing row_hashes")
                        local_match_status = "NO (hash mismatch)"
                    else:
                        local_match_status = f"YES (matches {db_path})"
            conn.close()
        except Exception as exc:
            local_match_status = f"ERROR reading local DB: {sanitize_error_message(exc)}"

    total = len(receipts)
    chain_status = "VALID" if not errors else f"BROKEN ({errors[0]})"

    report_lines = [
        "============================================================",
        "CHAKRA-DPI — S3 CLOUD AUDIT CHAIN VERIFIER",
        "============================================================",
        f"Case ID:             {case_id}",
        f"S3 Bucket:           {actual_bucket}",
        f"S3 Prefix:           {case_prefix}",
        f"Object Lock Status:  {object_lock_status}",
        f"Total Receipts:      {total}",
        f"Chain Integrity:     {chain_status}",
        f"Local Ledger Match:  {local_match_status}",
        "------------------------------------------------------------",
        "Receipt Sequence:",
        *details,
        "============================================================",
    ]

    if errors:
        report_lines.append(f"[FAIL] Verification failed with {len(errors)} error(s):")
        for err in errors:
            report_lines.append(f"  - {err}")
        return 1, "\n".join(report_lines)

    report_lines.append("[SUCCESS] Cloud audit chain integrity cryptographically verified.")
    return 0, "\n".join(report_lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify cryptographic hash chain of audit receipts stored in S3."
    )
    parser.add_argument("--case", required=True, help="Synthetic Case ID (e.g. CASE-2026-001)")
    parser.add_argument("--bucket", help="Target S3 bucket name (default: from config/env)")
    parser.add_argument("--region", help="AWS region (default: from config/env)")
    parser.add_argument("--prefix", help="S3 prefix (default: chakra-dpi/)")
    parser.add_argument(
        "--db",
        default="data/audit/compliance_ledger.db",
        help="Local SQLite ledger path for cross-referencing",
    )
    args = parser.parse_args()

    code, report = verify_s3_audit_chain(
        case_id=args.case,
        bucket=args.bucket,
        region=args.region,
        prefix=args.prefix,
        db_path=args.db,
    )
    print(report)
    sys.exit(code)


if __name__ == "__main__":
    main()
