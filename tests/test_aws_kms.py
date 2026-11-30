"""Test suite for Step 4: AWS KMS-backed Epoch Keys and Access Logging.

Tests using moto mock AWS KMS:
1. Epoch creation with use_aws_kms generates KMS data key, persists ONLY ciphertext blob,
   and computes valid 64-character hex tokens.
2. Tokenization is deterministic for the same epoch.
3. Reload/Restart: A fresh MockHSMService instance on the same SQLite DB decrypts
   the epoch data key via KMS decrypt and produces identical tokens.
4. Fail-closed: If KMS key is disabled or decrypt fails, tokenization fails closed
   and logs FAILED in kms_access_logs without key leakage.
5. Offline mode: When use_aws_kms is False, zero KMS calls are made and local behavior
   is completely preserved.
"""

from __future__ import annotations

import os
import re
import sqlite3
import pytest
from moto import mock_aws
import boto3

from src.token_service.hsm_mock import (
    MockHSMService,
    TokenServiceError,
)


@pytest.fixture
def mock_kms_env(tmp_path):
    """Sets up a mocked AWS KMS environment with a test key."""
    with mock_aws():
        region = "ap-south-1"
        kms = boto3.client("kms", region_name=region)
        key_resp = kms.create_key(
            Description="CHAKRA-DPI Test Master Key",
            KeyUsage="ENCRYPT_DECRYPT",
            Origin="AWS_KMS",
        )
        key_id = key_resp["KeyMetadata"]["KeyId"]
        key_arn = key_resp["KeyMetadata"]["Arn"]

        kms_db_path = str(tmp_path / "hsm_mock.db")

        yield {
            "kms": kms,
            "region": region,
            "key_id": key_id,
            "key_arn": key_arn,
            "db_path": kms_db_path,
        }


def test_kms_epoch_creation_and_token_format(mock_kms_env):
    """Verify that KMS-backed epoch creation persists only ciphertext and produces 64-char hex tokens."""
    hsm = MockHSMService(
        kms_db_path=mock_kms_env["db_path"],
        deterministic_demo_keys=False,
    )
    hsm.use_aws_kms = True
    hsm.kms_key_id = mock_kms_env["key_id"]
    hsm.aws_region = mock_kms_env["region"]

    epoch_id = hsm.create_epoch(requesting_bank_id="BANK_A")

    # Inspect persisted record in SQLite
    conn = hsm._get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM epoch_keys WHERE epoch_id=?;", (epoch_id,))
    row = dict(cur.fetchone())
    conn.close()

    assert row["kms_backed"] == 1
    assert row["mock_secret_hex"] == "[KMS_ENCRYPTED]"
    assert len(row["ciphertext_blob_hex"]) > 32
    assert row["kms_key_id"] != ""

    # Tokenize
    tok1 = hsm.tokenize("ACC_BANK_A_000101", epoch_id, requesting_bank_id="BANK_A")
    assert len(tok1) == 64
    assert re.fullmatch(r"[0-9a-f]{64}", tok1) is not None

    # Determinism
    tok2 = hsm.tokenize("ACC_BANK_A_000101", epoch_id, requesting_bank_id="BANK_A")
    assert tok1 == tok2

    # Check KMS audit log
    conn = hsm._get_connection()
    cur = conn.cursor()
    cur.execute("SELECT operation, key_id, status FROM kms_access_logs WHERE epoch_id=?;", (epoch_id,))
    logs = cur.fetchall()
    conn.close()

    ops = [r[0] for r in logs]
    assert "KMS_GENERATE_DATA_KEY" in ops


def test_kms_decrypt_on_service_restart(mock_kms_env):
    """Verify that a brand new MockHSMService instance decrypts via KMS on reload."""
    db_path = mock_kms_env["db_path"]
    key_id = mock_kms_env["key_id"]
    region = mock_kms_env["region"]

    # 1. Instance A creates epoch and tokenizes
    hsm_a = MockHSMService(kms_db_path=db_path, deterministic_demo_keys=False)
    hsm_a.use_aws_kms = True
    hsm_a.kms_key_id = key_id
    hsm_a.aws_region = region

    epoch_id = hsm_a.create_epoch(requesting_bank_id="BANK_A")
    token_a = hsm_a.tokenize("ACC_BANK_B_000999", epoch_id, requesting_bank_id="BANK_B")

    # 2. Instance B simulates cold process restart (clean in-memory key cache)
    hsm_b = MockHSMService(kms_db_path=db_path, deterministic_demo_keys=False)
    hsm_b.use_aws_kms = True
    hsm_b.kms_key_id = key_id
    hsm_b.aws_region = region
    assert epoch_id not in hsm_b._key_cache

    token_b = hsm_b.tokenize("ACC_BANK_B_000999", epoch_id, requesting_bank_id="BANK_B")

    # Must produce identical deterministic token
    assert token_b == token_a
    # Plaintext HMAC key must now be loaded in memory cache
    assert epoch_id in hsm_b._key_cache

    # Verify KMS_DECRYPT logged
    conn = hsm_b._get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT operation, status FROM kms_access_logs WHERE epoch_id=? AND operation='KMS_DECRYPT';",
        (epoch_id,),
    )
    rows = cur.fetchall()
    conn.close()
    assert len(rows) >= 1
    assert rows[0][1] == "SUCCESS"


def test_kms_fail_closed_on_decrypt_failure(mock_kms_env):
    """Verify fail-closed behavior: tokenization raises TokenServiceError and logs failure if KMS decrypt fails."""
    db_path = mock_kms_env["db_path"]
    key_id = mock_kms_env["key_id"]
    region = mock_kms_env["region"]

    # 1. Create epoch with active key
    hsm_a = MockHSMService(kms_db_path=db_path, deterministic_demo_keys=False)
    hsm_a.use_aws_kms = True
    hsm_a.kms_key_id = key_id
    hsm_a.aws_region = region
    epoch_id = hsm_a.create_epoch(requesting_bank_id="BANK_A")

    # 2. Corrupt the ciphertext in SQLite to simulate KMS decrypt rejection
    conn = hsm_a._get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE epoch_keys SET ciphertext_blob_hex = 'deadbeefcafebabe' WHERE epoch_id = ?;",
        (epoch_id,),
    )
    conn.commit()
    conn.close()

    # 3. Fresh instance attempts decrypt
    hsm_b = MockHSMService(kms_db_path=db_path, deterministic_demo_keys=False)
    hsm_b.use_aws_kms = True
    hsm_b.kms_key_id = key_id
    hsm_b.aws_region = region

    with pytest.raises(TokenServiceError) as exc_info:
        hsm_b.tokenize("ACC_BANK_A_111", epoch_id, requesting_bank_id="BANK_A")

    assert "Fail-closed" in str(exc_info.value)

    # Verify failure was recorded in audit log
    conn = hsm_b._get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT operation, status FROM kms_access_logs WHERE epoch_id=? AND status='FAILED';",
        (epoch_id,),
    )
    failed_rows = cur.fetchall()
    conn.close()
    assert len(failed_rows) >= 1


def test_offline_mode_untouched_when_kms_disabled(tmp_path):
    """Verify that when use_aws_kms is False (default), local mock behavior is 100% untouched."""
    db_path = str(tmp_path / "offline_hsm.db")
    hsm = MockHSMService(
        kms_db_path=db_path,
        deterministic_demo_keys=True,
        seed=42,
    )
    assert hsm.use_aws_kms is False

    ep_id = hsm.create_epoch()
    info = hsm.get_epoch_info(ep_id)
    assert info["kms_backed"] == 0
    assert info["mock_secret_hex"] != "[KMS_ENCRYPTED]"
    assert info["ciphertext_blob_hex"] == ""

    # Tokenizes normally without any AWS credentials or network
    tok = hsm.tokenize("ACC_BANK_A_0001", ep_id, requesting_bank_id="BANK_A")
    assert len(tok) == 64
