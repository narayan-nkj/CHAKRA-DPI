"""Optional AWS integration layer (boto3) for CHAKRA-DPI.

Provides:
- Safe, non-blocking S3 audit receipt archival with local persistent outbox.
- Model artifact backup and verified restore.
- Optional AWS KMS data-key generation for epoch secrets.
- Full local fallback when credentials/network are missing or disabled.
- Zero credential logging or exposure.
"""

from __future__ import annotations

import glob
import json
import logging
import os
import re
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger("chakra.aws_sync")

# S3 receipt schema version
RECEIPT_SCHEMA_VERSION = "1.0.0"

# Allowed keys in audit receipts (strict privacy boundary whitelist)
ALLOWED_RECEIPT_KEYS = {
    "schema_version",
    "receipt_id",
    "case_id",
    "event_type",
    "decision_type",
    "language_code",
    "timestamp",
    "chain_index",
    "prev_hash",
    "row_hash",
    "notice_body_sha256",
    "model_version",
    "feature_version",
    "run_id",
    "advisory_only",
    "disclaimer",
    "environment_marker",
}


@dataclass
class AwsConfig:
    """Configuration parameters for optional AWS integration."""

    enabled: bool = False
    region: str = "ap-south-1"
    s3_bucket: str = ""
    s3_prefix: str = "chakra-dpi/"
    use_aws_kms: bool = False
    kms_key_id: str = ""
    model_backup: bool = True
    upload_audit_receipts: bool = True
    connect_timeout_sec: int = 3
    read_timeout_sec: int = 5
    max_attempts: int = 2


@dataclass
class AwsStatus:
    """Current operational telemetry for the AWS integration."""

    enabled: bool
    region: str
    bucket: str
    credentials_found: bool
    reachable: bool
    last_sync_time: Optional[str]
    last_audit_hash: Optional[str]
    pending_outbox_count: int
    last_error: Optional[str]
    mode: str  # DISABLED, LOCAL FALLBACK, or CONNECTED
    use_kms: bool
    kms_key_id: str


def load_aws_config(config_path: str = "configs/simulation_v1.yaml") -> AwsConfig:
    """Load AWS configuration from YAML with environment variable overrides."""
    cfg = AwsConfig()

    # 1. Load from YAML if available
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                aws_block = data.get("aws", {})
                if isinstance(aws_block, dict):
                    cfg.enabled = bool(aws_block.get("enabled", cfg.enabled))
                    cfg.region = str(aws_block.get("region", cfg.region))
                    cfg.s3_bucket = str(aws_block.get("s3_bucket", cfg.s3_bucket))
                    cfg.s3_prefix = str(aws_block.get("s3_prefix", cfg.s3_prefix))
                    cfg.use_aws_kms = bool(aws_block.get("use_aws_kms", cfg.use_aws_kms))
                    cfg.kms_key_id = str(aws_block.get("kms_key_id", cfg.kms_key_id))
                    cfg.model_backup = bool(aws_block.get("model_backup", cfg.model_backup))
                    cfg.upload_audit_receipts = bool(
                        aws_block.get("upload_audit_receipts", cfg.upload_audit_receipts)
                    )
                    cfg.connect_timeout_sec = int(
                        aws_block.get("connect_timeout_sec", cfg.connect_timeout_sec)
                    )
                    cfg.read_timeout_sec = int(
                        aws_block.get("read_timeout_sec", cfg.read_timeout_sec)
                    )
                    cfg.max_attempts = int(aws_block.get("max_attempts", cfg.max_attempts))
        except Exception as exc:
            logger.warning("Failed to parse %s for aws config: %s", config_path, exc)

    # 2. Environment variable overrides (highest precedence)
    if "CHAKRA_AWS_ENABLED" in os.environ:
        val = os.environ["CHAKRA_AWS_ENABLED"].strip().lower()
        cfg.enabled = val in ("1", "true", "yes", "on")

    if "AWS_REGION" in os.environ:
        cfg.region = os.environ["AWS_REGION"].strip()
    elif "AWS_DEFAULT_REGION" in os.environ:
        cfg.region = os.environ["AWS_DEFAULT_REGION"].strip()

    if "CHAKRA_S3_BUCKET" in os.environ:
        cfg.s3_bucket = os.environ["CHAKRA_S3_BUCKET"].strip()

    if "CHAKRA_S3_PREFIX" in os.environ:
        cfg.s3_prefix = os.environ["CHAKRA_S3_PREFIX"].strip()

    if "CHAKRA_USE_AWS_KMS" in os.environ:
        val = os.environ["CHAKRA_USE_AWS_KMS"].strip().lower()
        cfg.use_aws_kms = val in ("1", "true", "yes", "on")

    if "CHAKRA_KMS_KEY_ID" in os.environ:
        cfg.kms_key_id = os.environ["CHAKRA_KMS_KEY_ID"].strip()

    # Ensure s3_prefix ends with /
    if cfg.s3_prefix and not cfg.s3_prefix.endswith("/"):
        cfg.s3_prefix = f"{cfg.s3_prefix}/"

    return cfg


def sanitize_error_message(err: Exception | str) -> str:
    """Return a short error message stripped of credentials, tokens, and file paths."""
    text = str(err)
    # Strip potential AWS access key patterns
    text = re.sub(r"AKIA[0-9A-Z]{16}", "[REDACTED_KEY]", text)
    # Strip long hex/base64 signatures or secret strings
    text = re.sub(r"[A-Za-z0-9+/=]{30,}", "[REDACTED]", text)
    # Keep only the first sentence / 120 chars
    first_line = text.split("\n")[0]
    if len(first_line) > 120:
        return first_line[:117] + "..."
    return first_line


class AwsSync:
    """Manages asynchronous outbox synchronization with S3 and KMS."""

    _instance: Optional[AwsSync] = None
    _lock = threading.Lock()

    def __init__(
        self,
        config: Optional[AwsConfig] = None,
        outbox_dir: str = "data/aws_outbox",
    ) -> None:
        self.config = config or load_aws_config()
        self.outbox_dir = outbox_dir
        os.makedirs(self.outbox_dir, exist_ok=True)

        self._s3_client: Any = None
        self._kms_client: Any = None
        self._last_sync_time: Optional[str] = None
        self._last_audit_hash: Optional[str] = None
        self._last_error: Optional[str] = None
        self._is_draining = False
        self._drain_lock = threading.Lock()

    @classmethod
    def get_instance(cls, config: Optional[AwsConfig] = None) -> AwsSync:
        """Singleton accessor for AwsSync coordinator."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(config=config)
            elif config is not None:
                cls._instance.config = config
            return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """Reset singleton instance (used in tests)."""
        with cls._lock:
            cls._instance = None

    def _get_boto_config(self) -> Any:
        try:
            from botocore.config import Config

            return Config(
                connect_timeout=self.config.connect_timeout_sec,
                read_timeout=self.config.read_timeout_sec,
                retries={"max_attempts": self.config.max_attempts},
            )
        except ImportError:
            return None

    def get_s3_client(self) -> Any:
        """Lazily initialize and return boto3 S3 client."""
        if self._s3_client is None:
            try:
                import boto3

                b_cfg = self._get_boto_config()
                if b_cfg:
                    self._s3_client = boto3.client(
                        "s3", region_name=self.config.region, config=b_cfg
                    )
                else:
                    self._s3_client = boto3.client("s3", region_name=self.config.region)
            except Exception as exc:
                self._last_error = sanitize_error_message(exc)
                logger.debug("Failed to initialize S3 client: %s", self._last_error)
                return None
        return self._s3_client

    def get_kms_client(self) -> Any:
        """Lazily initialize and return boto3 KMS client."""
        if self._kms_client is None:
            try:
                import boto3

                b_cfg = self._get_boto_config()
                if b_cfg:
                    self._kms_client = boto3.client(
                        "kms", region_name=self.config.region, config=b_cfg
                    )
                else:
                    self._kms_client = boto3.client("kms", region_name=self.config.region)
            except Exception as exc:
                self._last_error = sanitize_error_message(exc)
                logger.debug("Failed to initialize KMS client: %s", self._last_error)
                return None
        return self._kms_client

    def has_credentials(self) -> bool:
        """Check if AWS credentials are provided via environment or standard chain."""
        try:
            import boto3

            session = boto3.Session()
            creds = session.get_credentials()
            return creds is not None and creds.access_key is not None
        except Exception:
            return False

    def is_reachable(self) -> bool:
        """Check if configured S3 bucket is reachable."""
        if not self.config.enabled or not self.config.s3_bucket:
            return False
        client = self.get_s3_client()
        if client is None:
            return False
        try:
            client.head_bucket(Bucket=self.config.s3_bucket)
            return True
        except Exception as exc:
            self._last_error = sanitize_error_message(exc)
            return False

    def get_pending_outbox_count(self) -> int:
        """Return the count of un-synced receipt files waiting in local outbox."""
        if not os.path.exists(self.outbox_dir):
            return 0
        return len(glob.glob(os.path.join(self.outbox_dir, "*.json")))

    def get_status(self) -> AwsStatus:
        """Return structured telemetry for dashboard and health checks."""
        creds = self.has_credentials()
        pending = self.get_pending_outbox_count()

        if not self.config.enabled:
            mode = "DISABLED"
            reachable = False
        else:
            reachable = self.is_reachable()
            if creds and reachable:
                mode = "CONNECTED"
            else:
                mode = "LOCAL FALLBACK"

        return AwsStatus(
            enabled=self.config.enabled,
            region=self.config.region,
            bucket=self.config.s3_bucket,
            credentials_found=creds,
            reachable=reachable,
            last_sync_time=self._last_sync_time,
            last_audit_hash=self._last_audit_hash,
            pending_outbox_count=pending,
            last_error=self._last_error,
            mode=mode,
            use_kms=self.config.use_aws_kms,
            kms_key_id=self.config.kms_key_id,
        )

    def enqueue_receipt(self, receipt: Dict[str, Any]) -> str:
        """Validate receipt against privacy whitelist and store in persistent local outbox."""
        # Privacy whitelist enforcement: strip forbidden keys
        sanitized = {k: v for k, v in receipt.items() if k in ALLOWED_RECEIPT_KEYS}

        # Enforce required standard metadata
        sanitized.setdefault("schema_version", RECEIPT_SCHEMA_VERSION)
        sanitized.setdefault("environment_marker", "SYNTHETIC")

        receipt_id = sanitized.get(
            "receipt_id", f"rcpt_{int(time.time()*1000)}_{sanitized.get('chain_index', 0)}"
        )
        sanitized["receipt_id"] = receipt_id

        outbox_file = os.path.join(self.outbox_dir, f"{receipt_id}.json")
        tmp_file = f"{outbox_file}.tmp"

        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(sanitized, f, indent=2)
        os.replace(tmp_file, outbox_file)

        # Update last known audit hash from receipt
        if "row_hash" in sanitized:
            self._last_audit_hash = str(sanitized["row_hash"])

        # Trigger background upload if enabled
        if self.config.enabled:
            self.trigger_outbox_drain()

        return receipt_id

    def trigger_outbox_drain(self) -> None:
        """Spawn background non-blocking thread to drain outbox to S3."""
        if not self.config.enabled or not self.config.s3_bucket:
            return
        worker = threading.Thread(target=self._drain_worker, daemon=True, name="AwsSyncDrain")
        worker.start()

    def _drain_worker(self, blocking: bool = False) -> None:
        """Drain local outbox files into S3 in an idempotent, append-only order."""
        timeout = 5.0 if blocking else -1
        if not self._drain_lock.acquire(blocking=blocking, timeout=timeout):
            return
        try:
            client = self.get_s3_client()
            if client is None:
                return

            outbox_files = sorted(glob.glob(os.path.join(self.outbox_dir, "*.json")))
            for filepath in outbox_files:
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        receipt = json.load(f)

                    case_id = receipt.get("case_id", "SYN-GENERAL")
                    chain_idx = receipt.get("chain_index", 0)
                    row_hash = receipt.get("row_hash", "0" * 12)
                    short_hash = row_hash[:12] if len(row_hash) >= 12 else row_hash

                    # Append-only S3 key path: <prefix>audit/<case_id>/<chain_index:08d>-<row_hash[:12]>.json
                    s3_key = (
                        f"{self.config.s3_prefix}audit/{case_id}/"
                        f"{chain_idx:08d}-{short_hash}.json"
                    )

                    body_bytes = json.dumps(receipt, indent=2).encode("utf-8")
                    put_kwargs: Dict[str, Any] = {
                        "Bucket": self.config.s3_bucket,
                        "Key": s3_key,
                        "Body": body_bytes,
                        "ContentType": "application/json",
                        "Metadata": {
                            "schema_version": str(receipt.get("schema_version", RECEIPT_SCHEMA_VERSION)),
                            "run_id": str(receipt.get("run_id", "CHAKRA-RUN")),
                            "case_id": str(case_id),
                        },
                    }

                    # Server-side encryption configuration
                    if self.config.kms_key_id:
                        put_kwargs["ServerSideEncryption"] = "aws:kms"
                        put_kwargs["SSEKMSKeyId"] = self.config.kms_key_id
                    else:
                        put_kwargs["ServerSideEncryption"] = "AES256"

                    client.put_object(**put_kwargs)

                    # Update pointer key <prefix>audit/latest.json
                    latest_key = f"{self.config.s3_prefix}audit/latest.json"
                    latest_payload = {
                        "latest_case_id": case_id,
                        "latest_chain_index": chain_idx,
                        "latest_row_hash": row_hash,
                        "latest_key": s3_key,
                        "synced_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "environment_marker": "SYNTHETIC",
                    }
                    client.put_object(
                        Bucket=self.config.s3_bucket,
                        Key=latest_key,
                        Body=json.dumps(latest_payload, indent=2).encode("utf-8"),
                        ContentType="application/json",
                    )

                    # Successful upload: remove from local outbox and update telemetry
                    os.remove(filepath)
                    self._last_sync_time = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    self._last_audit_hash = row_hash
                    self._last_error = None

                except Exception as exc:
                    self._last_error = sanitize_error_message(exc)
                    logger.debug("Outbox item upload failed for %s: %s", filepath, self._last_error)
                    # Stop draining this batch on error (will retry next trigger)
                    break
        finally:
            self._drain_lock.release()

    def sync_outbox_now(self) -> int:
        """Synchronously drain outbox (used in tests or manual trigger). Returns count synced."""
        before = self.get_pending_outbox_count()
        self._drain_worker(blocking=True)
        after = self.get_pending_outbox_count()
        return before - after
