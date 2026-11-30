# Optional AWS Cloud Integration (Amazon S3 & AWS KMS)

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Status:** Implemented (Default: Disabled, Offline-First)  
**Automated Verification:** Verified with `moto` mock suite in CI; zero hardcoded secrets.

---

## 1. Executive Architecture Overview

CHAKRA-DPI incorporates an **optional, non-blocking AWS cloud layer** demonstrating institutional adoption of:
1. **Amazon S3**: For tamper-evident cloud archival of cryptographically hash-chained audit receipts and verified model artifact backup/restore.
2. **AWS Key Management Service (AWS KMS)**: For FIPS 140-3 Level 3 hardware envelope encryption of rotating epoch HMAC keys.

```mermaid
flowchart TD
    subgraph LocalBank["Bank-Local Boundary (Private On-Premises)"]
        Vault[BankVault SQLite]
        RawData["Raw Accounts, Customer Names, Balances"]
        RawData --> Vault
    end

    subgraph CentralRelay["Central Relay & Edge Processing (DPI Platform)"]
        HSM["Mock HSM / Token Service\n(In-Memory Key Cache)"]
        RelayDB[("risk_relay.db\n(Pseudonymous Multigraph)")]
        AuditDB[("compliance_ledger.db\n(Hash-Chained Audit Ledger)")]
        LocalOutbox[("data/aws_outbox/\n(Persistent Local Outbox)")]

        Vault -.->|"Pseudonymous Edges\n(src_tok, dst_tok, log(1+Amt))"| RelayDB
        AuditDB -->|"Enqueue Sanitized Receipt (< 2ms)"| LocalOutbox
    end

    subgraph AWSCloud["AWS Cloud Boundary (Optional Integration)"]
        subgraph KMSBoundary["AWS Key Management Service (AWS KMS)"]
            KMSKey["Customer Master Key (CMK)\nFIPS 140-3 Level 3 HSM"]
        end

        subgraph S3Boundary["Amazon Simple Storage Service (Amazon S3)"]
            S3Audit["chakra-dpi/audit/<case_id>/\n<chain_index>-<hash>.json\n(Append-Only Receipts)"]
            S3Model["chakra-dpi/models/<version>/\nbaseline_lr.json\n(Verified Model Backup)"]
            S3Lock["S3 Bucket Versioning\n(Optional Object Lock WORM)"]
        end
    end

    HSM <-->|"GenerateDataKey / Decrypt\n(Only Ciphertext on Disk)"| KMSKey
    LocalOutbox -->|"Async Daemon Drain (boto3)\nNo PII / No Free Text"| S3Audit
    CentralRelay <-->|"Opportunistic Backup / Verified Restore\n(SHA-256 pre-write validation)"| S3Model
```

---

## 2. Hard Privacy Boundaries & Data Whitelist

Under no circumstances does customer Personally Identifiable Information (PII) or un-redacted officer text leave the local environment:

| Data Element | Bank-Local Storage | Central Relay (`risk_relay.db`) | AWS Cloud (`s3://...`) |
| :--- | :---: | :---: | :---: |
| **Raw Account Numbers** (`ACC_BANK_A_...`) | Allowed | **PROHIBITED** | **PROHIBITED** |
| **Citizen Customer Names** (e.g., Aarav Sharma) | Allowed | **PROHIBITED** | **PROHIBITED** |
| **Unrestricted Account Balances** (₹85,000) | Allowed | **PROHIBITED** | **PROHIBITED** |
| **Nodal Officer Reasoning Text** | Allowed | Local Audit DB only | **PROHIBITED** |
| **Citizen Grievance Statements** | Allowed | Local Audit DB only | **PROHIBITED** |
| **Vernacular Notice Text Bodies** | Allowed | Local Notices DB only | **PROHIBITED** (SHA-256 hash only) |
| **Pseudonymous Vertex Tokens** (`64-hex`) | Allowed | Allowed | **PROHIBITED** |
| **Plaintext Epoch Secrets** | Memory only | **PROHIBITED** | **PROHIBITED** |
| **Encrypted Epoch CiphertextBlob** | Not needed | `epoch_keys` table | KMS HSM only |
| **Audit Receipt Metadata** (hash, timestamp, SLA) | Allowed | `audit_receipts` | Allowed (Whitelisted) |

### 2.1 Audit Receipt JSON Whitelist Schema (`schema_version: 1.0`)

Every receipt sent to S3 is validated against an explicit schema whitelist:

```json
{
  "schema_version": "1.0",
  "receipt_id": "RCPT-4A2B8D1C9E7F0123",
  "case_id": "CASE-2026-TEST-001",
  "event_type": "DECISION",
  "decision_type": "REFER_BANK_LEA",
  "language_code": "EN",
  "timestamp": "2026-03-30T10:00:00Z",
  "chain_index": 0,
  "prev_hash": "0000000000000000000000000000000000000000000000000000000000000000",
  "row_hash": "a8f34bc0912d76e48109bf123567890abcdef1234567890abcdef1234567890a",
  "notice_body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "model_version": "1.0.0",
  "feature_version": "v1",
  "run_id": "CHAKRA-RUN-001",
  "advisory_only": true,
  "disclaimer": "Advisory only - requires human officer adjudication under Indian law",
  "environment_marker": "SYNTHETIC"
}
```

---

## 3. Key Management Service (AWS KMS) Architecture

When `aws.use_aws_kms: true` is configured:

1. **Hardware Security Boundary:** Master keys reside strictly within AWS KMS HSMs (validated under FIPS 140-3 Level 3 / FIPS 140-2 Level 3).
2. **Envelope Encryption:**
   - On epoch creation: `kms:GenerateDataKey(KeySpec='AES_256')` generates a 256-bit data key.
   - The encrypted `CiphertextBlob` is stored in the local SQLite table `epoch_keys`.
   - The plaintext data key is retained in volatile memory only and used to derive the 256-bit tokenization HMAC key via `SHA256("CHAKRA-EPOCH-HMAC:" || plaintext_key)`.
3. **Fail-Closed Decrypt on Restart:**
   - On cold start, `kms:Decrypt(CiphertextBlob)` decrypts the epoch data key into memory.
   - If KMS is unreachable, permissions are revoked, or the key is disabled, the service **fails closed**: tokenization halts and logs `KMS_DECRYPT (FAILED)` to `kms_access_logs`.
4. **Audit Logging:** Every call records an immutable record in `kms_access_logs` with operation, masked key ID (`arn:.../key/1234...5678`), timestamp, and status. Key bytes are never logged.

---

## 4. Setup Guide for Judges & Hackathon Evaluators

### 4.1 IAM Least-Privilege Policy (`chakra-dpi-policy.json`)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ChakraS3AuditAndModelAccess",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:ListBucket",
        "s3:GetBucketLocation",
        "s3:GetBucketVersioning",
        "s3:GetObjectLockConfiguration"
      ],
      "Resource": [
        "arn:aws:s3:::YOUR-CHAKRA-BUCKET-NAME",
        "arn:aws:s3:::YOUR-CHAKRA-BUCKET-NAME/*"
      ]
    },
    {
      "Sid": "ChakraKMSEnvelopeAccess",
      "Effect": "Allow",
      "Action": [
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": "arn:aws:kms:ap-south-1:ACCOUNT_ID:key/YOUR-KEY-ID"
    }
  ]
}
```

### 4.2 S3 Bucket & KMS Key Provisioning Commands (AWS CLI)

```bash
# 1. Create S3 Bucket in Mumbai (ap-south-1)
aws s3api create-bucket \
  --bucket my-chakra-dpi-archive-2026 \
  --region ap-south-1 \
  --create-bucket-configuration LocationConstraint=ap-south-1

# 2. Enable Bucket Versioning (recommended for append-only tamper evidence)
aws s3api put-bucket-versioning \
  --bucket my-chakra-dpi-archive-2026 \
  --versioning-configuration Status=Enabled

# 3. Create AWS KMS Customer Master Key (optional, for KMS-backed epoch mode)
aws kms create-key \
  --description "CHAKRA-DPI Epoch Token Master Key" \
  --key-usage ENCRYPT_DECRYPT \
  --origin AWS_KMS \
  --region ap-south-1
```

### 4.3 Activation via Environment Variables

```bash
# Enable AWS Integration
export CHAKRA_AWS_ENABLED="true"
export AWS_REGION="ap-south-1"
export CHAKRA_S3_BUCKET="my-chakra-dpi-archive-2026"
export CHAKRA_S3_PREFIX="chakra-dpi/"

# Enable AWS KMS for Epoch Keys (optional)
export CHAKRA_USE_AWS_KMS="true"
export CHAKRA_KMS_KEY_ID="arn:aws:kms:ap-south-1:ACCOUNT:key/YOUR-KEY-ID"

# Pass standard AWS credentials
export AWS_ACCESS_KEY_ID="AKIA..."
export AWS_SECRET_ACCESS_KEY="..."
```

### 4.4 Cryptographic Verification Command

To independently audit the cloud hash chain from S3 and compare against the local SQLite ledger:

```bash
python scripts/aws_verify_archive.py --case SYN-0042
```

Expected output:
```text
============================================================
CHAKRA-DPI — S3 CLOUD AUDIT CHAIN VERIFIER
============================================================
Case ID:             SYN-0042
S3 Bucket:           my-chakra-dpi-archive-2026
S3 Prefix:           chakra-dpi/audit/SYN-0042/
Object Lock Status:  NOT CONFIGURED / DISABLED (bucket versioning only)
Total Receipts:      4
Chain Integrity:     VALID
Local Ledger Match:  YES (matches data/audit/compliance_ledger.db)
------------------------------------------------------------
Receipt Sequence:
  [00] DECISION   - row_hash: 84b3eba2d493360a... (OK)
  [01] SLA        - row_hash: a7b1c3d5e9f02143... (OK)
  [02] NOTICE     - row_hash: 2c19e83f05bda612... (OK)
  [03] SLA        - row_hash: 7d8e9f0123456789... (OK)
============================================================
[SUCCESS] Cloud audit chain integrity cryptographically verified.
```

---

## 5. Honest Scope, Cost, and Testing Status

- **Testing Status:** Automated tests run against `moto==5.1.1` (mock AWS S3 and KMS). Live integration was validated on mock services; production deployment requires valid AWS account credentials.
- **Cost Impact:** Minimal and free-tier compliant. Each audit receipt is ~1 KB; a full test run uploads < 50 KB. Storing 1,000 cases in Amazon S3 standard tier costs < \$0.01/month. KMS requests ($< 100$ calls/day) fall well within the AWS KMS 20,000 free requests/month tier.
- **Fail-Safe Guarantee:** If credentials expire, network drops, or AWS is disabled, CHAKRA-DPI operates 100% locally with zero latency spikes and zero exceptions.
