# CHAKRA-DPI Privacy Engineering & Residual Linkability Notes

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Governing Principles:** NFR Privacy Transparency & PRD Section 3 (Layer 2)  
**Last Updated:** 2026-11-22  

---

## 1. Executive Privacy Transparency Declaration

CHAKRA-DPI enforces strict physical and cryptographic boundaries to prevent customer Personally Identifiable Information (PII) from leaving bank firewalls. However, in full alignment with academic and regulatory honesty:

> [!IMPORTANT]
> **Pseudonymity is NOT Full Anonymity:**  
> The identifiers used in the Central Risk Relay (`data/central/risk_relay.db`) are **epoch-scoped pseudonyms** generated via $\text{HMAC-SHA-256}(\text{account\_id}, K_{\text{epoch}})$, not unconditionally anonymous identities. While raw names, account numbers, and balances never leave bank premises, **residual linkability exists** through side-channel metadata.

---

## 2. Vector Analysis of Residual Linkability

### 2.1 Graph Topology & Neighborhood Linkability
Within an active key epoch, the mapping from account identifier to HMAC token is deterministic:
$$\forall u, \quad \text{HMAC}(u, K_{\text{epoch}}) \to \text{token}_u$$
Consequently, all edges involving node $u$ share the exact same pseudonymous vertex $\text{token}_u$. An adversary with access to the central risk multigraph $G_t = (V, E_t)$ can observe:
* **Degree Centrality:** In-degree and out-degree fan-out distributions.
* **Neighborhood Fingerprinting:** Persistent sub-graph motifs (e.g., a merchant regularly transacting with the same cluster of 20 loyal customer nodes).
* **Cross-Bank Route Continuity:** End-to-end paths across participating institutions.

### 2.2 Temporal & Amount Side-Channel Correlation
Even though amounts are transformed into $\log(1 + \text{Amount})$ and account numbers are replaced with hashes, metadata correlation remains possible:
1. **Timestamp Correlation ($\Delta t$):** High-velocity transactions occurring within seconds of an external observable event (e.g., an ATM cash-out or point-of-sale terminal swipe) can be correlated by an adversary observing both live payment rails and the central relay.
2. **Amount Granularity ($\log(1 + \text{Amount})$):** The function $f(x) = \log(1 + x)$ is strictly monotonic and invertible:
   $$x = \exp(f(x)) - 1$$
   While the log transformation prevents raw balances from sitting in plain text, unique or uncommon transaction values (e.g., ₹4,99,999.00) remain distinct fingerprints in the central store.

### 2.3 Threat Model: Key Leakage & Dictionary / Rainbow Table Attacks
If a 256-bit epoch secret $K_{\text{epoch}}$ is compromised (e.g. through HSM intrusion or insider threat):
* The adversary can mount an **offline dictionary attack**. Because the universe of valid bank account numbers or phone numbers/VPAs is finite and structured, an attacker can pre-compute $\text{HMAC}(v, K_{\text{epoch}})$ for all candidate accounts and immediately invert all pseudonyms in the database.
* **Defense Implemented:** 
  - Epoch rotation limits key exposure to a strict 24-hour window.
  - Emergency key revocation (`is_revoked = 1`) immediately invalidates compromised epochs.
  - Rate limiting prevents brute-force token matching across the central boundary.

---

## 3. Cryptographic & Architectural Defenses

| Privacy Defense Layer | Implementation in CHAKRA-DPI | Efficacy & Trade-Off |
| :--- | :--- | :--- |
| **Physical Isolation** | 4 separate SQLite databases on disk; BankVault enforces path boundaries by design. | Eliminates accidental cross-database SQL joins; enforces zero-PII egress at the filesystem level. |
| **24-Hour Sliding Key Rotation** | Rotating 256-bit HMAC keys with a dual-key overlap window. | Breaks permanent cross-temporal linkability; tokens generated in Week 1 cannot be linked to Week 2 without bridge metadata. |
| **Fail-Closed Boundary Models** | `LocalFeaturePayload` Pydantic model with `extra="forbid"`. | Automatically rejects any extra field (e.g., `account_id`, `synthetic_name`, `balance_inr`) at runtime. |
| **Strict Rate-Limiting** | Per-bank query quotas enforced by Mock HSM. | Prevents automated scraping and brute-force identity matching across institutional boundaries. |
| **No Bulk Export API** | Central Risk Service exposes edge ingestion and single-token advisory queries only. | Prohibits bulk pseudonym mapping extraction. |

---

## 4. Benchmark Comparison: HMAC vs. Private Set Intersection (PSI)

In Phase 07, CHAKRA-DPI introduces a comparative compute lab benchmarking pseudonymous HMACs against cryptographic **Private Set Intersection (PSI)**:

* **HMAC Approach (Current Baseline):**  
  * *Pros:* Sub-millisecond latency ($< 0.05$ ms per edge), zero specialized hardware requirements, highly efficient on CPU.
  * *Trade-Off:* Relies on trust in the multi-party KMS / HSM layer; residual metadata linkability exists.
* **Cryptographic PSI Approach:**  
  * *Pros:* Cryptographically zero metadata leakage; institutions learn strictly the intersection of flagged accounts.
  * *Trade-Off:* Exponentially higher computational complexity and network bandwidth overhead (orders of magnitude slower than CPU-first requirements).
  * *Educational Cryptographic Notice:* The DH-PSI benchmark lab utilizes RFC 2409 Oakley Group 2 (`RFC2409_MODP_1024_SAFE_PRIME`, 1024-bit MODP safe prime). 1024-bit Diffie-Hellman is below modern cryptographic security recommendations (which mandate $\ge 2048$-bit MODP or Curve25519 ECC per NIST SP 800-57) and is implemented strictly for an **EDUCATIONAL benchmark** to demonstrate algorithmic complexity and communication rounds without CPU throttling. Production deployment of multi-party cryptographic intersection requires modern curve-based PSI protocols.

---

## 5. Deterministic Demo Key Mode (Honesty & Reproducibility Notice)

> [!WARNING]
> **Deterministic Demo Keys are Predictable:**  
> When `deterministic_demo_keys: true` is configured in `configs/simulation_v1.yaml`, the Mock HSM derives epoch keys via:
> $$\text{epoch\_key} = \text{HMAC-SHA-256}(\text{demo\_master\_secret}, \text{epoch\_id})$$
> where $\text{demo\_master\_secret} = \text{SHA-256}(\text{"CHAKRA-DEMO-MASTER-SEED-"}\parallel\text{seed})$.  
> **Predictability Warning:** Because the master seed is static and published in configuration files, deterministic demo keys are completely predictable. Anyone with the simulation seed can pre-derive all epoch keys and invert/link pseudonyms across runs. This mode exists **strictly for test suite determinism, automated CI regression verification, and reproducibility of the synthetic demo**. In any non-demo deployment, true hardware random entropy (`secrets.token_bytes(32)`) or FIPS 140-3 Level 3 HSM silicon TRNG is mandatory.

---

## 6. AWS KMS-Backed Epoch Keys (Optional Envelope Encryption Mode)

CHAKRA-DPI supports an optional cloud key-management integration via **AWS Key Management Service (AWS KMS)**:

* **Master Key Isolation:** The master Customer Master Key (CMK) lives strictly inside AWS KMS Hardware Security Modules (FIPS 140-3 / FIPS 140-2 Level 3 hardware security boundary). Master key material never leaves AWS infrastructure.
* **Envelope Encryption Architecture:**
  1. On `create_epoch()`, `MockHSMService` calls `kms.generate_data_key(KeyId=kms_key_id, KeySpec="AES_256")`.
  2. The AWS KMS HSM returns a 256-bit data key in plaintext and an encrypted `CiphertextBlob`.
  3. **Zero Plaintext on Disk:** Only the encrypted `CiphertextBlob` is stored on disk in SQLite (`epoch_keys.ciphertext_blob_hex`). The column `mock_secret_hex` is replaced with `"[KMS_ENCRYPTED]"`. Plaintext keys are NEVER written to disk.
  4. **In-Memory HMAC Derivation:** The tokenization HMAC key is derived in volatile RAM via $\text{SHA-256}(\text{"CHAKRA-EPOCH-HMAC:"} \parallel \text{plaintext\_bytes})$.
  5. **Restart & Fail-Closed Decrypt:** On process restart, `MockHSMService` decrypts the `CiphertextBlob` by calling `kms.decrypt()`. If KMS is unreachable, network connectivity fails, or IAM credentials are invalid, the service **fails closed**: tokenization requests are blocked, and an audit event (`KMS_DECRYPT`, status: `FAILED`) is logged to `kms_access_logs`.
* **KMS Audit Trail & Zero Leakage:** Every KMS operation (`KMS_GENERATE_DATA_KEY`, `KMS_DECRYPT`) writes an immutable record to `kms_access_logs` capturing operation, masked key ID (`arn:.../key/1234...5678`), timestamp, and status. Key bytes are never logged or stored.
* **Honest Scope Limitation:** *Tested with a mock (`moto`) only; requires an active AWS KMS key ARN and valid AWS credentials in production.*

---

*This document is maintained as part of the official transparency artifacts.*
