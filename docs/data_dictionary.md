# CHAKRA-DPI Data Dictionary & Privacy Boundary Matrix

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Governing Standard:** `docs/PRD.md` Section 4 and Constitutional Guardrails  
**Last Updated:** 2026-11-22  

---

## 1. Privacy Boundary Architecture Overview

The system strictly enforces physical data segregation across **4 isolated SQLite database files**.

```text
========================================================================================
[BANK-LOCAL FIREWALL: INSIDE PREMISES] (data/banks/bank_{a..e}.db)
- Holds Raw PII: Account numbers, synthetic names, local balances, transaction histories.
- Holds Private Reverse-Map: local_token_map (Account ID <-> Token).
------------------------------ STRICT PRIVACY BOUNDARY ---------------------------------
[MOCK HSM / KMS LAYER] (data/kms/hsm_mock.db)
- Holds 24h Epoch Secrets (mock_secret_hex) and KMS access logs. Zero transaction data.
----------------------------------------------------------------------------------------
[CENTRAL RISK RELAY] (data/central/risk_relay.db)
- Zero PII: Only 64-char HMAC tokens, log(1+Amt), delta_t, and model advisory scores.
----------------------------------------------------------------------------------------
[COMPLIANCE & AUDIT LEDGER] (data/audit/compliance_ledger.db)
- Zero PII: Append-only hash-chained human decisions, notices, SLA clocks, and disputes.
========================================================================================
```

---

## 2. Bank-Local Vaults (`data/banks/bank_{a..e}.db`)

### Table: `accounts`
Stores customer master records. **STRICTLY CONFIDENTIAL — Stays inside local bank premises.**

Each bank also instantiates one internal nodal clearing account (`ACC_{BANK_ID}_NPCI_INWARD`, e.g., `ACC_BANK_A_NPCI_INWARD`) to record inward cross-bank transfers without storing sender identity from other banks.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `account_id` | `TEXT` | `PRIMARY KEY` | **INSIDE Bank Firewall (PII)** | Bank-internal unique account number (e.g. `ACC_BANK_A_000001` or `ACC_BANK_A_NPCI_INWARD`). |
| `bank_id` | `TEXT` | `NOT NULL` | **INSIDE Bank Firewall** | Canonical bank identifier (`BANK_A` to `BANK_E`). |
| `synthetic_name` | `TEXT` | `NOT NULL` | **INSIDE Bank Firewall (PII)** | Simulated customer full name. |
| `account_type` | `TEXT` | `CHECK(IN ('retail', 'kirana_merchant', 'student', 'nodal_whitelisted'))` | **INSIDE Bank Firewall** | Behavioral category for activity baselining. |
| `merchant_size_tier` | `TEXT` | `NULLABLE` | **INSIDE Bank Firewall** | Merchant tier: `micro`, `small`, `medium`. |
| `account_age_days` | `INTEGER` | `NOT NULL` | **INSIDE Bank Firewall** | Account tenure in days; used for cold-start (<14d) routing. |
| `balance_inr` | `REAL` | `NOT NULL` | **INSIDE Bank Firewall (PII)** | Current unencumbered account balance in INR. |
| `mu_90d` | `REAL` | `DEFAULT 0.0` | **INSIDE Bank Firewall** | 90-day historical mean daily volume. |
| `sigma_90d` | `REAL` | `DEFAULT 1.0` | **INSIDE Bank Firewall** | 90-day volume standard deviation. |
| `m_local_score` | `REAL` | `DEFAULT 0.5` | **INSIDE Bank Firewall** | Composite merchant protection metric $M_{\text{local}} \in [0, 1]$. |

### Table: `raw_transactions`
Stores core banking raw transaction entries.

**Cross-Bank Inward Settlement:** For cross-bank transactions, the sender bank logs the customer's account as `src_account_id` and the external account as `dst_account_id`. The receiving bank logs the inward transfer with `src_account_id = ACC_{RECEIVER}_NPCI_INWARD` and `scenario_label = {scenario}_incoming`. This guarantees that the receiver bank cannot access or infer the sender bank's customer PII.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `txn_id` | `TEXT` | `PRIMARY KEY` | **INSIDE Bank Firewall** | Unique transaction reference string. |
| `src_account_id` | `TEXT` | `NOT NULL, FK(accounts)` | **INSIDE Bank Firewall (PII)** | Debited internal account identifier. |
| `dst_account_id` | `TEXT` | `NOT NULL` | **INSIDE Bank Firewall (PII)** | Credited counterparty account identifier. |
| `amount_inr` | `REAL` | `NOT NULL` | **INSIDE Bank Firewall (PII)** | Unmasked transaction value in INR. |
| `channel` | `TEXT` | `CHECK(IN ('UPI', 'IMPS', 'RTGS'))` | **INSIDE Bank Firewall** | Inter-bank payment rail used. |
| `timestamp` | `TEXT` | `NOT NULL` (Indexed) | **INSIDE Bank Firewall** | ISO-8601 transaction initiation timestamp. |
| `scenario_label` | `TEXT` | `NULLABLE` | **INSIDE Bank Firewall** | Ground-truth simulation tag (e.g. `konnagar_scam_hop_2`). |

### Table: `local_token_map`
Local reverse-lookup table enabling the bank to map central advisories back to customer accounts.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `token_hash` | `TEXT` | `PRIMARY KEY` | **INSIDE Bank Firewall** | 64-character hex HMAC-SHA-256 token. |
| `account_id` | `TEXT` | `NOT NULL, FK(accounts)` | **INSIDE Bank Firewall (PII)** | Internal account ID corresponding to the token. |
| `epoch_id` | `TEXT` | `NOT NULL` | **INSIDE Bank Firewall** | Key epoch ID during which token was generated. |
| `created_at` | `TEXT` | `NOT NULL` | **INSIDE Bank Firewall** | Mapping generation timestamp. |

---

## 3. Mock KMS / HSM Store (`data/kms/hsm_mock.db`)

**CRYPTOGRAPHIC ISOLATION GUARANTEE:** This store manages 256-bit rotating HMAC keys. Raw account numbers are normalized via `normalize_account_identifier` prior to hashing. No account identifiers, transaction logs, or customer balances are ever stored in KMS tables.

### Table: `epoch_keys`
Stores rotating cryptographic secrets managed by the simulated multi-party KMS.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `epoch_id` | `TEXT` | `PRIMARY KEY` | **Mock KMS / HSM Store** | Unique epoch identifier (e.g. `EPOCH-2026-11-22`). |
| `mock_secret_hex` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | 256-bit mock secret key (64 hex characters). |
| `valid_from` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Epoch start timestamp (ISO-8601 UTC). |
| `valid_to` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Epoch scheduled end timestamp (24h lifespan). |
| `overlap_until` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Grace period expiration for dual-key transition window. |
| `is_revoked` | `INTEGER` | `DEFAULT 0` | **Mock KMS / HSM Store** | Emergency revocation flag ($0 = \text{active}, 1 = \text{revoked}$). |

### Table: `kms_access_logs`
Audit log recording every key issuance and tokenization request.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `log_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | **Mock KMS / HSM Store** | Unique access log entry identifier. |
| `requesting_bank_id` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Requesting bank (`BANK_A` ... `BANK_E`). |
| `epoch_id` | `TEXT` | `NOT NULL, FK(epoch_keys)` | **Mock KMS / HSM Store** | Target epoch identifier. |
| `operation` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Operation performed (`TOKENIZE`, `ROTATE`, `REVOKE`). |
| `timestamp` | `TEXT` | `NOT NULL` | **Mock KMS / HSM Store** | Log entry timestamp (ISO-8601 UTC). |

---

## 4. Central Risk Relay (`data/central/risk_relay.db`)

**ZERO RAW PII GUARANTEE:** This database contains zero customer names, account numbers, Aadhaar numbers, or raw balances.

### Table: `pseudonymous_edges`
Cross-bank transaction edges ingested for temporal graph traversal.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `edge_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Zero PII Relay)** | Unique ingested edge UUID. |
| `src_token` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Zero PII Relay)** | 64-char HMAC-SHA-256 origin pseudonym. |
| `dst_token` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Zero PII Relay)** | 64-char HMAC-SHA-256 destination pseudonym. |
| `log_amount` | `REAL` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Transformed value: $\log(1 + \text{Amount})$. |
| `delta_t_sec` | `REAL` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Inter-transaction delta time in seconds. |
| `channel_id` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Channel identifier (`UPI`, `IMPS`, `RTGS`). |
| `source_bank_id` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Originating institutional ID (`BANK_A` ... `BANK_E`). |
| `epoch_id` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Tokenization epoch ID. |
| `event_ts` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Zero PII Relay)** | Transaction initiation timestamp. |
| `ingested_ts` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Timestamp when edge arrived at central relay. |

### Table: `advisory_cases`
Advisory outputs produced by the temporal graph scoring engine.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `case_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Zero PII Relay)** | Case reference ID (e.g. `CASE-SYN-0042`). |
| `target_token` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Zero PII Relay)** | Flagged account's pseudonymous HMAC token. |
| `score_p` | `REAL` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Calibrated probability score $p \in [0, 1]$. |
| `score_band` | `TEXT` | `CHECK(IN ('PRIORITY', 'ADDITIONAL_REVIEW', 'NO_ELEVATED_ALERT'))` | **OUTSIDE Bank (Zero PII Relay)** | Advisory priority band. |
| `feature_values_json` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | JSON map of feature values ($V_p, H_{\text{entropy}}, Z_{\text{dorm}}, M_{\text{local}}$). |
| `feature_contributions_json`| `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Signed linear attributions ($w_i \cdot x_i$). |
| `linked_tokens_json` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | JSON list of upstream/downstream subgraph tokens. |
| `participating_banks_count` | `INTEGER` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Count of participating banks in path (provenance). |
| `total_banks_count` | `INTEGER` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Total ecosystem banks (e.g. 5). |
| `stale_feed_flag` | `INTEGER` | `DEFAULT 0` | **OUTSIDE Bank (Zero PII Relay)** | Warning flag ($1$ if any upstream bank feed $>300\text{s}$ stale). |
| `model_version` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Model artifact version identifier. |
| `feature_version` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Feature schema version identifier. |
| `run_id` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Zero PII Relay)** | Evaluation / simulation run ID. |
| `created_at` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Zero PII Relay)** | Case generation timestamp. |

---

## 5. Compliance & Audit Ledger (`data/audit/compliance_ledger.db`)

**IMMUTABILITY GUARANTEE:** All tables in this database are append-only. SQLite triggers reject any `UPDATE` or `DELETE` attempt with an `ABORT` exception.

### Table: `reviewer_decisions`
Records Nodal Officer determinations on advisory cases.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `decision_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Audit Ledger)** | Unique decision identifier UUID. |
| `case_id` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Audit Ledger)** | Reference to `advisory_cases.case_id`. |
| `reviewer_id` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Officer badge/system ID (e.g. `OFFICER_WB_042`). |
| `decision_type` | `TEXT` | `CHECK(IN ('REFER_BANK_LEA', 'NO_ACTION', 'REQUEST_CUSTOMER_EXPLANATION'))` | **OUTSIDE Bank (Audit Ledger)** | Formal human determination rendered. |
| `officer_reasoning` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Plain-language statutory justification text. |
| `decided_at` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Timestamp of decision execution. |
| `prev_hash` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | SHA-256 hash of the immediately preceding ledger row. |
| `row_hash` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Cryptographic row signature: $\text{SHA256}(\text{prev\_hash} \parallel \text{payload\_json})$. |

### Table: `customer_notices`
Stores multi-lingual notices generated for innocent customer explanation windows.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `notice_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Audit Ledger)** | Unique advisory notice UUID. |
| `case_id` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Audit Ledger)** | Target advisory case ID. |
| `language` | `TEXT` | `CHECK(IN ('EN', 'BN', 'HI'))` | **OUTSIDE Bank (Audit Ledger)** | Advisory language: English, Bengali, Hindi. |
| `template_version` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Deterministic notice template version. |
| `reason_codes_json` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Standard plain-language reason codes. |
| `notice_body` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Rendered notice text containing surgical lien details. |
| `generated_at` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Notice generation timestamp. |

### Table: `sla_clock_events`
Tracks statutory 60-day deadlines mandated under RBI Draft KYC Directions 2026 (Annex III).

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `clock_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Audit Ledger)** | Unique SLA clock tracking UUID. |
| `case_id` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Audit Ledger)** | Target advisory case ID. |
| `t0_advisory_ts` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | $T_0$: Advisory timestamp when lien logged. |
| `d20_explanation_due` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | $T_0 + 20\text{ days}$: Customer notice & explanation window deadline. |
| `d30_bank_decision_due` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | $T_0 + 30\text{ days}$: Bank internal determination cap ($D_{20} + 10\text{ days}$). |
| `d60_lea_hard_cap` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | $T_0 + 60\text{ days}$: Statutory ceiling ($D_{30} + 30\text{ days}$). |
| `current_status` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | `WITHIN_CUSTOMER_WINDOW`, `WITHIN_BANK_WINDOW`, `WITHIN_LEA_WINDOW`, `RESOLVED_NO_ACTION`, `RESOLVED_CONFIRMED`, `EXPIRED_UNRESOLVED`. |
| `extension_note` | `TEXT` | `NULLABLE` | **OUTSIDE Bank (Audit Ledger)** | Documented extension rationale if applicable. |

### Table: `grievance_disagreement_log`
Audit log recording formal customer disagreements and officer responses.

| Column Name | Data Type | Constraints | Privacy Boundary Side | Description |
| :--- | :--- | :--- | :--- | :--- |
| `entry_id` | `TEXT` | `PRIMARY KEY` | **OUTSIDE Bank (Audit Ledger)** | Disagreement entry UUID. |
| `case_id` | `TEXT` | `NOT NULL` (Indexed) | **OUTSIDE Bank (Audit Ledger)** | Target advisory case ID. |
| `actor` | `TEXT` | `CHECK(IN ('CUSTOMER', 'OFFICER'))` | **OUTSIDE Bank (Audit Ledger)** | Submitting party (`CUSTOMER` or `OFFICER`). |
| `statement_text` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Verbatim dispute or rebuttal text. |
| `escalation_ref` | `TEXT` | `NULLABLE` | **OUTSIDE Bank (Audit Ledger)** | External Banking Ombudsman / LEA case reference. |
| `logged_at` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Dispute log timestamp. |
| `prev_hash` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | SHA-256 hash of preceding grievance row. |
| `row_hash` | `TEXT` | `NOT NULL` | **OUTSIDE Bank (Audit Ledger)** | Cryptographic signature: $\text{SHA256}(\text{prev\_hash} \parallel \text{payload\_json})$. |

---

## 6. Ground-Truth Dataset (`data/ground_truth/`)

**EVALUATION-ONLY BOUNDARY:** These datasets exist strictly on local researcher/evaluator storage for benchmarking detection accuracy, fairness, and false alert rates. They are **never ingested into or accessible by** Central Risk Relay (`risk_relay.db`) or Compliance Ledger (`compliance_ledger.db`).

### File: `data/ground_truth/labels.csv`
Account-level ground-truth annotations across normal users, fraud rings, and hard negatives.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `account_id` | `TEXT` | `PRIMARY KEY` | Target account identifier. |
| `bank_id` | `TEXT` | `NOT NULL` | Bank holding the account (`BANK_A` ... `BANK_E`). |
| `account_type` | `TEXT` | `NOT NULL` | `retail`, `kirana_merchant`, `student`, `nodal_whitelisted`. |
| `is_mule` | `INTEGER` | `0 or 1` | Ground-truth binary flag: `1` for fraudulent mule; `0` for benign / hard negative. |
| `scenario_label` | `TEXT` | `NOT NULL` | Archetype label (e.g., `konnagar_scam_mule_hop_2`, `konnagar_scam_innocent_kirana`, `durga_puja_surge_merchant`, `student_fee_passthrough`). |
| `disputed_lien_inr`| `REAL` | `NOT NULL` | Disputed amount attributable to this account (e.g. ₹2,500 for innocent kirana proportionality demo; ₹500,000 for scam mules). |
| `unrestricted_balance_inr` | `REAL` | `NOT NULL` | Genuine funds eligible for unrestricted operations (e.g. ₹85,000 for innocent kirana proportionality demo). |
| `case_id` | `TEXT` | `NULLABLE` | Case identifier for UI reproduction (e.g. `SYN-0042`). |
| `notes` | `TEXT` | `NULLABLE` | Analytical rationale documenting why an entity is a fraud mule or hard negative. |

### File: `data/ground_truth/txn_labels.csv`
Transaction-level ground-truth annotations for precision-recall evaluation.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `txn_id` | `TEXT` | `PRIMARY KEY` | Unique transaction reference string. |
| `src_account_id` | `TEXT` | `NOT NULL` | Sending account identifier. |
| `dst_account_id` | `TEXT` | `NOT NULL` | Receiving account identifier. |
| `amount_inr` | `REAL` | `NOT NULL` | Transaction amount in INR. |
| `channel` | `TEXT` | `NOT NULL` | Payment rail: `UPI`, `IMPS`, `RTGS`. |
| `timestamp` | `TEXT` | `NOT NULL` | ISO-8601 transaction initiation timestamp. |
| `scenario_label` | `TEXT` | `NOT NULL` | Injected scenario identifier. |
| `is_fraud` | `INTEGER` | `0 or 1` | `1` if transaction is part of an illicit ring; `0` if normal/benign. |
| `sending_bank` | `TEXT` | `NOT NULL` | Sending bank identifier. |
| `receiving_bank` | `TEXT` | `NOT NULL` | Receiving bank identifier. |

---

## 7. Bank Boundary Egress Payload (`LocalFeaturePayload`)

**PRIVACY WHITELIST & FAIL-CLOSED ENFORCEMENT:** The bank-local feature extractor outputs strictly the fields in this payload to the Central Risk Relay. Pydantic schema validation is configured with `extra="forbid"`, which raises an exception if any unauthorized field (e.g. `account_id`, `synthetic_name`, `balance_inr`) is passed.

| Field Name | Type | Validation / Constraints | Privacy Guarantee |
| :--- | :--- | :--- | :--- |
| `token_hash` | `str` | Exactly 64 hex characters | Epoch-scoped pseudonymous HMAC-SHA-256 token. |
| `z_dormancy` | `float` | Dimensionless | $(V_{24\text{h}} - \mu_{90\text{d}}) / (\sigma_{90\text{d}} + 1.0)$. |
| `m_local` | `float` | Clamped to $[0.0, 1.0]$ | Composite merchant protection score: $w_a R_{\text{repeat}} + w_b (1 - S_{\text{sweep}}) + w_c T_{\text{age\_tier}}$. |
| `cold_start` | `bool` | `True` or `False` | Flag indicating fallback to commercial peer-cohort metrics (<14 days). |
| `source_bank_id` | `str` | `BANK_A` ... `BANK_E` | Canonical institutional identifier for graph edge routing. |

---

## 8. Temporal Graph Engine & In-Memory Multigraph Schema (`src/risk_service/graph_engine.py`)

**CENTRAL RISK RELAY IN-MEMORY GRAPH ($G_t = (V, E_t)$):**  
Operates exclusively on pseudonymous HMAC-SHA-256 tokens and scaled amounts ($w(e) = \log(1 + \text{Amount})$). Zero account numbers, synthetic customer names, or raw bank-vault balances enter this engine.

### In-Memory Multigraph Edge Attributes (`nx.MultiDiGraph`)
Edges represent directional cross-bank fund movements active within the rolling window $\Delta T$ (default 3,600s).

| Attribute | Type | Description |
| :--- | :--- | :--- |
| `edge_id` | `str` | Unique deterministic identifier ($\text{HMAC}(\text{txn\_id})$). |
| `amount_inr` | `float` | Inferred or explicit transaction value ($\ge \text{INR } 1,000$). |
| `log_amount` | `float` | Monotonically scaled edge weight: $w(e) = \log(1 + \text{Amount})$. |
| `delta_t_sec` | `float` | Interval since the sending account's preceding inbound credit ($\tau_{\text{hold}}$). |
| `channel_id` | `str` | Payment system rail (`UPI`, `IMPS`, `RTGS`). |
| `source_bank_id` | `str` | Canonical institutional identifier of origin bank. |
| `epoch_id` | `str` | Active token rotation epoch UUID. |
| `event_ts` | `str` | Canonical ISO-8601 UTC timestamp of transaction execution. |
| `event_unix` | `float` | Floating-point POSIX epoch timestamp used for min-heap expiration. |

### Node Feature Vector (`NodeFeatures`)
Computed per pseudonymous token $u \in V$ over the active sliding window:

| Feature Name | Type | Mathematical Formula / Definition | Reference |
| :--- | :--- | :--- | :--- |
| `token` | `str` | 64-character hexadecimal HMAC token. | PRD Section 3 Layer 2 |
| `v_p` | `float` | $V_p(u, \Delta T) = \left(\frac{\min(W_{\text{in}}, W_{\text{out}})}{W_{\text{in}} + \epsilon}\right) \cdot \exp(-\lambda \cdot \overline{\tau}_{\text{hold}}(u))$ | PRD Section 5.1, Eq 1 |
| `h_out` | `float` | $H_{\text{out}}(u) = -\sum_{v \in N_{\text{out}}(u)} p_{uv} \log_2(p_{uv})$ where $p_{uv} = \frac{w(u, v)}{W_{\text{out}}}$ | PRD Section 5.1, Eq 2 |
| `h_in` | `float` | $H_{\text{in}}(u) = -\sum_{s \in N_{\text{in}}(u)} q_{su} \log_2(q_{su})$ where $q_{su} = \frac{w(s, u)}{W_{\text{in}}}$ | Fan-in counterpart |
| `in_degree` | `int` | Number of incoming edges to token $u$ in active window. | Network topology |
| `out_degree` | `int` | Number of outgoing edges from token $u$ in active window. | Network topology |
| `in_volume_inr` | `float` | Total raw inbound volume in INR over active window. | Flow aggregation |
| `out_volume_inr` | `float` | Total raw outbound volume in INR over active window. | Flow aggregation |
| `log_in_volume` | `float` | $W_{\text{in}}(u) = \sum_{e \in E_{\text{in}}(u)} \log(1 + \text{Amount}_e)$. | PRD Section 5.1 |
| `log_out_volume` | `float` | $W_{\text{out}}(u) = \sum_{e \in E_{\text{out}}(u)} \log(1 + \text{Amount}_e)$. | PRD Section 5.1 |
| `mean_holding_time_sec` | `float` | $\overline{\tau}_{\text{hold}}(u) = \frac{1}{\|E_{\text{out}}(u)\|} \sum_{e \in E_{\text{out}}(u)} \Delta t_e$. | PRD Section 5.1 |
| `distinct_upstream_2hop` | `int` | Count of unique predecessor tokens within 2 hops. | Multi-hop analysis |
| `distinct_downstream_2hop` | `int` | Count of unique successor tokens within 2 hops. | Multi-hop analysis |
| `inbound_volume_2hop_inr` | `float` | Aggregate volume entering 1-hop predecessors from 2-hop ancestors. | Multi-hop analysis |
| `outbound_volume_2hop_inr` | `float` | Aggregate volume exiting 1-hop successors toward 2-hop descendants. | Multi-hop analysis |
| `feature_version` | `str` | Identifier string matching configuration schema (`features_v1`). | PRD Section 5.1 |
| `as_of_ts` | `str` | ISO-8601 UTC timestamp of feature evaluation. | Temporal auditability |

---

## 9. Machine Learning Feature Table & Chronological Dataset Splits Schema (`src/risk_service/dataset.py`)

**OFFLINE MODEL TRAINING & EVALUATION BOUNDARY:**  
These feature tables are assembled exclusively within the offline modeling and validation pipeline (`src/risk_service/dataset.py`). Ground-truth annotations (`is_mule`, `is_fraud`, `scenario_label`, `ring_id`) are joined from `data/ground_truth/` and are **never written into or stored in** Central Risk Relay (`risk_relay.db`).

### Feature Table Columns (`data/splits/{train,val,test}.parquet` and `.csv`)
One record per token per scoring event:

| Column Name | Data Type | Source / Derivation | Description |
| :--- | :--- | :--- | :--- |
| `token` | `str` | Central Risk Relay / Mock HSM | 64-character pseudonymous HMAC-SHA-256 token. |
| `scoring_ts` | `str` | Transaction execution time | ISO-8601 UTC timestamp of the scoring event ($t$). |
| `scoring_unix` | `float` | POSIX timestamp | Floating-point timestamp for temporal ordering and anti-leakage filtering. |
| `edge_id` | `str` | Pseudonymous edge reference | Deterministic edge identifier (`EDGE-XXXX`). |
| `v_p` | `float` | `TemporalGraphEngine` | Pass-Through Velocity: flow ratio discounted by holding time decay $\exp(-\lambda \overline{\tau}_{\text{hold}})$. |
| `h_out` | `float` | `TemporalGraphEngine` | Recipient Distribution Shannon Entropy: $H_{\text{out}}(u) = -\sum p_{uv} \log_2(p_{uv})$. |
| `h_in` | `float` | `TemporalGraphEngine` | Sender Fan-In Shannon Entropy: $H_{\text{in}}(u) = -\sum q_{su} \log_2(q_{su})$. |
| `z_dormancy` | `float` | `BankVault` / local features | Dormancy-to-spike z-score: $(V_{24\text{h}} - \mu_{90\text{d}}) / (\sigma_{90\text{d}} + 1.0)$. |
| `m_local` | `float` | `BankVault` / local features | Composite merchant protection metric $\in [0, 1]$. |
| `in_degree` | `int` | `TemporalGraphEngine` | Count of inward edges incident to token inside active rolling window. |
| `out_degree` | `int` | `TemporalGraphEngine` | Count of outward edges incident to token inside active rolling window. |
| `in_volume_inr` | `float` | `TemporalGraphEngine` | Cumulative inbound transaction volume in INR. |
| `out_volume_inr` | `float` | `TemporalGraphEngine` | Cumulative outbound transaction volume in INR. |
| `log_in_volume` | `float` | `TemporalGraphEngine` | $W_{\text{in}} = \sum \log(1 + \text{Amount})$. |
| `log_out_volume` | `float` | `TemporalGraphEngine` | $W_{\text{out}} = \sum \log(1 + \text{Amount})$. |
| `mean_holding_time_sec` | `float` | `TemporalGraphEngine` | Average holding duration across outgoing transfers inside window. |
| `distinct_upstream_2hop` | `int` | `TemporalGraphEngine` | Unique tokens reachable within 2 upstream hops. |
| `distinct_downstream_2hop` | `int` | `TemporalGraphEngine` | Unique tokens reachable within 2 downstream hops. |
| `inbound_volume_2hop_inr` | `float` | `TemporalGraphEngine` | 2-hop upstream aggregate fund volume in INR. |
| `outbound_volume_2hop_inr` | `float` | `TemporalGraphEngine` | 2-hop downstream aggregate fund volume in INR. |
| `cold_start` | `int` | `BankVault` | Binary flag: `1` if account age $< 14$ days (peer-cohort fallback); `0` otherwise. |
| `source_bank_id` | `str` | Bank Vault | Originating bank identifier (`BANK_A` ... `BANK_E`). |
| `is_mule` | `int` | Ground Truth (`labels.csv`) | Account-level label: `1` if account belongs to a fraud ring; `0` if normal/benign. |
| `is_fraud` | `int` | Ground Truth (`txn_labels.csv`) | Transaction-level label: `1` if specific transaction is illicit; `0` if normal. |
| `scenario_label` | `str` | Ground Truth | Specific behavioral scenario identifier. |
| `ring_id` | `str` | Ground Truth | Cohesive ring grouping: `konnagar_scam`, `smurfing_fan_out`, `concentrator_fan_in`, `unjoined_leakage`, `dormant_awakening`, `durga_puja_surge`, `student_fee`, `normal`. |
| `split` | `str` | Chronological Splitter | Partition assignment: `train` (60%), `val` (20%), or `test` (20%). |

---

## 10. Central Risk Service API Data Contracts (`src/risk_service/api.py`)

All API interactions strictly adhere to zero-PII boundary validation and statutory advisory-only constraints.

### 10.1 Ingest Edge Payload Contract (`POST /ingest/edges`)
* **Privacy Pre-condition:** Rejects any payload containing raw bank columns (`account_id`, `synthetic_name`, `balance_inr`, `mu_90d`, `sigma_90d`) with HTTP 422.

| Field Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `edge_id` | `str` | Format `EDGE-[0-9A-F]{16}` | Deterministic edge identifier. |
| `src_token` | `str` | 64 lowercase hex characters | Pseudonymous sender token. |
| `dst_token` | `str` | 64 lowercase hex characters | Pseudonymous receiver token. |
| `log_amount` | `float` | $\ge 0.0$ | Compressed transfer volume $\ln(1 + \text{Amount})$. |
| `amount_inr` | `float` (optional) | $\ge 0.0$ | Raw transfer amount used for statutory INR 1,000 thresholding. |
| `delta_t_sec` | `float` (optional) | $\ge 0.0$ | Holding duration delta in seconds. |
| `channel_id` | `str` | In `('UPI', 'IMPS', 'RTGS')` | Interbank payment rail. |
| `source_bank_id` | `str` | Bank identifier (e.g. `BANK_A`) | Contributing participating institution. |
| `epoch_id` | `str` | Non-empty string | Active KMS epoch key identifier. |
| `event_ts` | `str` | ISO-8601 UTC timestamp | Transaction creation time. |

### 10.2 Advisory Score Response Contract (`POST /score/{target_token}`)

| Field Name | Data Type | Value Range / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `advisory_only` | `bool` | Constant `true` | Constitutional invariant: output is strictly non-autonomous advisory intelligence. |
| `disclaimer` | `str` | Statutory text string | Mandatory citizen protection disclaimer. |
| `case_id` | `str` | `SYN-XXXX` sequence (`SYN-0042` for Konnagar) | Unique advisory case reference. |
| `target_token` | `str` | 64 lowercase hex | Evaluated pseudonymous token. |
| `score_p` | `float` | $[0.0, 1.0]$ | Baseline probability score. |
| `calibrated_score_p`| `float` (optional)| $[0.0, 1.0]$ | Platt-calibrated posterior probability. |
| `score_band` | `str` | `PRIORITY`, `ADDITIONAL_REVIEW`, `NO_ELEVATED_ALERT` | Tri-band triage recommendation. |
| `feature_values` | `dict` | Float map (`v_p`, `h_out`, `z_dormancy`, `m_local`) | Raw computed feature metrics. |
| `feature_contributions` | `dict` | Float map ($C_i = w_i \cdot x_i$) | Signed linear additive attributions. |
| `intercept` | `float` | Real number | Population prior log-odds baseline ($b$). |
| `raw_logit` | `float` | Real number | Total log-odds: $b + \sum C_i$. |
| `reason_codes` | `list[dict]` | Standardized code list | Human-readable compliance justification codes. |
| `linked_tokens` | `list[str]` | 64-hex token strings | Connected tokens in the 2-hop ego neighborhood. |
| `coverage_ratio` | `str` | Format `X of Y` (e.g. `2 of 5`) | Ratio of participating banks in the flow. |
| `participating_banks_count` | `int` | $\ge 1$ | Count of distinct participating banks in path. |
| `total_banks_count` | `int` | Ecosystem total (5) | Total banks in clearing ecosystem. |
| `stale_feed_flag` | `int` | `0` or `1` | Flag indicating upstream bank feed delay $> 300\text{s}$. |
| `feed_freshness` | `dict` | Float map per bank | Seconds elapsed since latest edge per bank. |
| `partial_visibility_warning` | `str` (optional) | Text string or `null` | Alert when path touches unjoined institutions (e.g. BANK_D, BANK_E). |
| `model_version` | `str` | Semantic version string | Deployed model artifact identifier. |
| `feature_version` | `str` | Schema identifier | Feature extraction schema version. |
| `run_id` | `str` | Execution identifier | Central relay run identifier. |
| `created_at` | `str` | ISO-8601 UTC timestamp | Advisory generation timestamp. |





