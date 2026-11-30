#!/usr/bin/env python3
"""CHAKRA-DPI AWS Configuration & Diagnostic Checker.

Verifies:
- Standard AWS credential chain presence (without printing any secrets).
- Masked STS caller identity.
- S3 bucket reachability, versioning, and Object Lock status.
- AWS KMS key usability and status.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.aws_sync import load_aws_config, sanitize_error_message


def mask_account_id(account_id: str) -> str:
    """Mask account id to protect privacy (e.g. 123456789012 -> 1234****9012)."""
    if not account_id or len(account_id) < 8:
        return "****"
    return f"{account_id[:4]}****{account_id[-4:]}"


def mask_arn(arn: str) -> str:
    """Mask account ID portion of an ARN."""
    import re
    return re.sub(r":\d{12}:", ":[REDACTED_ACCOUNT]:", arn)


def run_diagnostics() -> Dict[str, Any]:
    cfg = load_aws_config()
    report: Dict[str, Any] = {
        "aws_enabled": cfg.enabled,
        "region": cfg.region,
        "s3_bucket": cfg.s3_bucket or "(not configured)",
        "kms_key_id": cfg.kms_key_id or "(not configured)",
        "credentials_found": False,
        "caller_account_masked": None,
        "caller_arn_masked": None,
        "bucket_reachable": False,
        "bucket_versioning": "Unknown",
        "bucket_object_lock": "Disabled",
        "kms_usable": False,
        "kms_status": "Not configured",
        "errors": [],
    }

    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        report["errors"].append("boto3 / botocore not installed")
        return report

    b_cfg = Config(connect_timeout=cfg.connect_timeout_sec, read_timeout=cfg.read_timeout_sec, retries={"max_attempts": cfg.max_attempts})

    # 1. Credentials & STS Identity
    try:
        sts = boto3.client("sts", region_name=cfg.region, config=b_cfg)
        caller = sts.get_caller_identity()
        report["credentials_found"] = True
        report["caller_account_masked"] = mask_account_id(caller.get("Account", ""))
        report["caller_arn_masked"] = mask_arn(caller.get("Arn", ""))
    except Exception as exc:
        report["credentials_found"] = False
        report["errors"].append(f"STS Identity Check: {sanitize_error_message(exc)}")

    # 2. S3 Bucket Inspection
    if cfg.s3_bucket and report["credentials_found"]:
        try:
            s3 = boto3.client("s3", region_name=cfg.region, config=b_cfg)
            s3.head_bucket(Bucket=cfg.s3_bucket)
            report["bucket_reachable"] = True

            # Versioning
            v_resp = s3.get_bucket_versioning(Bucket=cfg.s3_bucket)
            report["bucket_versioning"] = v_resp.get("Status", "Disabled (Not Enabled)")

            # Object Lock
            try:
                ol_resp = s3.get_object_lock_configuration(Bucket=cfg.s3_bucket)
                if ol_resp.get("ObjectLockConfiguration", {}).get("ObjectLockEnabled") == "Enabled":
                    report["bucket_object_lock"] = "Enabled (Immutable)"
            except Exception:
                report["bucket_object_lock"] = "Disabled / Not Configured"

        except Exception as exc:
            report["bucket_reachable"] = False
            report["errors"].append(f"S3 Bucket Check: {sanitize_error_message(exc)}")

    # 3. KMS Key Inspection
    if cfg.kms_key_id and report["credentials_found"]:
        try:
            kms = boto3.client("kms", region_name=cfg.region, config=b_cfg)
            k_resp = kms.describe_key(KeyId=cfg.kms_key_id)
            meta = k_resp.get("KeyMetadata", {})
            enabled = meta.get("Enabled", False)
            state = meta.get("KeyState", "Unknown")
            report["kms_usable"] = enabled and state == "Enabled"
            report["kms_status"] = f"{state} (Enabled={enabled})"
        except Exception as exc:
            report["kms_usable"] = False
            report["kms_status"] = "Error"
            report["errors"].append(f"KMS Key Check: {sanitize_error_message(exc)}")

    return report


def main() -> int:
    print("=== CHAKRA-DPI AWS Configuration & Diagnostic Check ===")
    diag = run_diagnostics()

    print(f"AWS Feature Enabled:     {diag['aws_enabled']}")
    print(f"Target Region:           {diag['region']}")
    print(f"S3 Bucket:               {diag['s3_bucket']}")
    print(f"KMS Key ID:              {diag['kms_key_id']}")
    print("-------------------------------------------------------")
    print(f"Credentials Found:       {diag['credentials_found']}")
    if diag['caller_account_masked']:
        print(f"Caller Account (Masked): {diag['caller_account_masked']}")
        print(f"Caller ARN (Masked):     {diag['caller_arn_masked']}")
    print(f"S3 Bucket Reachable:     {diag['bucket_reachable']}")
    print(f"S3 Versioning Status:    {diag['bucket_versioning']}")
    print(f"S3 Object Lock Status:   {diag['bucket_object_lock']}")
    print(f"KMS Key Usable:          {diag['kms_usable']} ({diag['kms_status']})")
    print("-------------------------------------------------------")

    if diag["errors"]:
        print("Diagnostic Notes / Warnings:")
        for err in diag["errors"]:
            print(f"  • {err}")

    # Return 0 even if offline; this is a diagnostic utility
    return 0


if __name__ == "__main__":
    sys.exit(main())
