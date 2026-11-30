# CHAKRA-DPI Security & Privacy Threat Model

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Governing Standard:** `docs/PRD.md` Section 3 (Architecture & Threat Surface) & Section 4 (Security & Privacy Boundary)  
**Methodology:** STRIDE Classification + Asset/Actor Threat Risk Matrix  
**Current Milestone:** Phase 1 Closeout (Foundations & Physical Isolation)  
**Last Updated:** 2026-11-22  

---

## 1. System Overview & Physical Trust Boundaries

CHAKRA-DPI operates a multi-party federated architecture designed to detect cross-bank rapid mule velocity without pooling raw customer PII or transaction balances.

```text
========================================================================================
[BANK PREMISES: TRUST BOUNDARY A] (Inside Bank Vault - data/banks/bank_{a..e}.db)
- Assets: Core Banking Systems (CBS), raw account numbers, KYC PII, account balances.
- Threat Actors: Compromised bank staff, external cyber attackers targeting bank perimeter.
------------------------------- PHYSICAL PRIVACY FIREWALL -------------------------------
[KMS / HSM LAYER: TRUST BOUNDARY B] (Dedicated Hardware Security Module - data/kms/)
- Assets: 256-bit Rotating Master Secrets ($K_{\text{epoch}}$), access audit trails.
- Threat Actors: Rogue KMS operator, cryptographic side-channel adversary.
------------------------------- ZERO-PII NETWORK EGRESS ---------------------------------
[CENTRAL RISK RELAY: TRUST BOUNDARY C] (Central Orchestrator - data/central/risk_relay.db)
- Assets: Pseudonymous multigraph $G_t = (V, E_t)$, log-scaled weights $w(e)$, velocity $V_p$.
- Threat Actors: Central cloud insider, subpoena/warrant overreach, curious consortium peer.
------------------------------- STATUTORY RECORDKEEPING ---------------------------------
[COMPLIANCE AUDIT STORE: TRUST BOUNDARY D] (Append-Only Ledger - data/audit/)
- Assets: Hash-chained case records, grievance entries, statutory SLA clocks.
- Threat Actors: Malicious nodal officer attempting to alter freeze logs or cover SLA breaches.
========================================================================================
```

---

## 2. Threat Actors & Asset Taxonomy

### Primary Assets
1. **Raw Customer PII & Financial Sovereignty:** Account numbers, names, unencumbered balances, and citizen livelihood (protection against erroneous accounts freezes).
2. **Rotating Cryptographic Secrets:** Ephemeral master key $K_{\text{epoch}}$ generated inside the HSM.
3. **Pseudonymous Topology:** Multigraph edge list $(u, v, w(e), \Delta t)$ indicating flow timing and volume share.
4. **Audit Trail Integrity:** Hash-chained ledger of case escalations, officer signatures, and citizen grievances.

### Threat Actors
- **Actor A (Curious / Malicious Participating Bank):** A consortium member bank attempting to deanonymize competitors' customers or siphon market intelligence.
- **Actor B (Rogue Central Insider / Cloud Provider):** An operator with direct physical or root access to `risk_relay.db`.
- **Actor C (Organized Cybercrime / Mule Herders):** Fraud syndicates executing rapid laundering hops (e.g. Konnagar chain) attempting to evade detection or poison graph features.
- **Actor D (Complacent Nodal Officer):** Authorized bank official subject to cognitive fatigue or automation bias, rubber-stamping freeze advisories without independent verification.

---

## 3. Comprehensive STRIDE Threat Matrix

The table below catalogs the 9 critical threats identified across the CHAKRA-DPI lifecycle, detailing existing repo controls, residual risks, and production requirements.

| # | Threat Description & STRIDE Category | Likelihood | Impact | Existing Mitigation in Repository | Residual Risk in Prototype | Production-Grade Requirement |
| :-: | :--- | :---: | :---: | :--- | :--- | :--- |
| **1** | **Key Compromise & Dictionary Attack**<br>*(Information Disclosure / Spoofing)* | Medium | Critical | • HMAC-SHA-256 tokens using 256-bit entropy keys.<br>• Account canonicalization prefixes (`BANK_A:ACC_001`).<br>• 24-hour key rotation with 24-hour sliding dual-key overlap.<br>• Emergency revocation API (`revoke()`). | Secrets stored as hex text in SQLite `hsm_mock.db` rather than physical tamper-responding silicon. | Dedicated FIPS 140-3 Level 3/4 Hardware Security Modules (e.g., Thales payShield / AWS CloudHSM) with strict zero-export policies. |
| **2** | **Token Linkability & Metadata Re-identification**<br>*(Information Disclosure)* | High | High | • Identifiers rotate every 24h (`epoch_id`).<br>• Monotonic log amount compression: $w(e) = \log(1 + A)$.<br>• Fractional amounts masked.<br>• Delta-t integer second resolution.<br>• Statutory threshold filter ($\ge \text{INR } 1,000$). | High-degree or high-volume outliers may be re-identified via graph isomorphism attacks if counterparty graphs are leaked. | Differential Privacy (DP) edge perturbation, randomized $\Delta t$ jittering ($\pm 2\text{s}$ Laplace noise), and synthetic k-anonymity checks on graph degree distributions. |
| **3** | **Malicious or Curious Participating Bank**<br>*(Elevation of Privilege / Info Disclosure)* | Medium | High | • Bank-local physical isolation: banks only host their own `bank_{id}.db`.<br>• Reverse token mapping (`local_token_map`) stored strictly on local bank disk.<br>• No API exists to query global token maps. | A bank could precompute HMACs of all its own accounts and look for matching tokens in central alerts. | Zero-Knowledge Proofs (ZKP) or Blinded PSI-OPRF ensuring banks cannot confirm token membership of non-consenting counterparty banks. |
| **4** | **Rogue Insider at Central Service**<br>*(Tampering / Information Disclosure)* | Low | High | • Central database (`risk_relay.db`) schema completely devoid of PII columns.<br>• Automated regex scanner rejects any table holding `ACC_BANK_*` or customer names.<br>• Pydantic `LocalFeaturePayload` uses `extra="forbid"`. | Central admin can view topological structure, token degrees, and pass-through velocities of all accounts. | Confidential Computing (AMD SEV-SNP / Intel SGX enclaves) where multigraph features are computed strictly inside encrypted memory enclaves. |
| **5** | **Replay or Poisoned Edge Injection**<br>*(Tampering / Repudiation)* | Medium | Medium | • Edge deduplication: $\text{edge\_id} = \text{HMAC}(\text{canonical\_txn\_id})$.<br>• Strict monotonic timestamp ordering in `replay_from_db`.<br>• Expired edges dropped via min-heap window cutoff. | Adversary with write access to SQLite central store could inject synthetic edges into the sliding window. | Cryptographically signed mTLS edge submission payloads with bank-specific digital signatures (X.509 certificates verified against NPCI root CA). |
| **6** | **Unjoined-Bank Blind Spot**<br>*(System Blindness / Evasion)* | High | High | • Explicit scenario modeling (`unjoined_leakage`).<br>• Inward clearing nodal mirror records (`ACC_NPCI_INWARD`).<br>• Outgoing edges to external banks flagged with destination bank identifier (`BANK_D`, `BANK_E`). | Laundering ring that completely exits participating banks into unjoined cooperative banks cannot be tracked further. | Regulatory mandate (RBI statutory circular) requiring universal participation across all Scheduled Commercial Banks, RRBs, and Payment Banks. |
| **7** | **Audit-Ledger Tampering**<br>*(Repudiation / Tampering)* | Low | High | • SQLite triggers prohibiting `UPDATE` and `DELETE` on `review_decisions` and `grievance_disagreement_log`.<br>• Cryptographic SHA-256 hash chaining: $\text{row\_hash} = \text{SHA256}(\text{prev\_hash} \parallel \text{payload})$. | Host superuser can rewrite the SQLite file and recompute hash chains from scratch. | Forward-secure hardware WORM (Write Once, Read Many) optical storage or anchoring block hashes to an external public transparency log / RFC 6962 ledger. |
| **8** | **Automation Bias (Officers Rubber-Stamping Advisories)**<br>*(Human Error / False Flags)* | High | High | • Advisories explicitly labeled `UNCALIBRATED_ADVISORY_ONLY`.<br>• Signed feature contributions ($w_i \cdot x_i$) displayed on UI.<br>• Two-stage confirmation required before lien execution.<br>• Mandated human-in-the-loop decision capture. | Overworked nodal officers under 24h pressure may click 'Approve All' without reading counter-evidence. | Mandatory active UI friction: requiring nodal officers to select explicit affirmative evidence justifications before submitting a debit freeze. |
| **9** | **False-Positive Harm to Legitimate Kirana Merchants**<br>*(Unjust Economic Harm)* | High | Critical | • Composite merchant score $M_{\text{local}} = w_a R_{\text{repeat}} + w_b (1 - S_{\text{sweep}}) + w_c T_{\text{age\_tier}}$.<br>• Statutory proportional surgical lien (only freezing disputed amount, e.g. ₹2,500, preserving unrestricted balance, e.g. ₹85,000).<br>• 24h review grace period. | Merchants receiving rare one-off tourist payments during festival rushes could have lower $R_{\text{repeat}}$. | Direct merchant whitelisting API, integration with GSTN / Udyam business registration APIs, and instant digital appeal workflows via UPI apps. |

---

## 4. Deep-Dive Threat Analysis

### Threat 1: Key Compromise & Offline Dictionary Attacks
- **Vulnerability:** In an HMAC-SHA-256 tokenization scheme, if the key $K_{\text{epoch}}$ is leaked, an attacker with a list of known Indian account numbers (or phone numbers used in UPI) can compute offline HMACs:
  $$\text{Target Token} \stackrel{?}{=} \text{HMAC}_{K}(\text{"BANK\_A:ACC\_000001"})$$
- **Mitigation Architecture:**
  - Key lifetimes are strictly constrained to 24 hours. Once rotated, compromised older keys cannot be used to decrypt future traffic.
  - Salted account identifiers: account IDs are normalized with canonical bank prefixes, preventing cross-bank dictionary collision.
  - **AWS KMS Envelope Encryption (Optional Layer):** When `aws.use_aws_kms: true` is enabled, the master key lives in AWS KMS HSMs (FIPS 140-3 Level 3). Only encrypted data keys (`CiphertextBlob`) reside in SQLite; plaintext keys exist strictly in volatile RAM. Process restarts decrypt keys on-demand and fail closed upon any network or IAM anomaly.
- **Production Requirement:** In production, $K_{\text{epoch}}$ must be generated and sealed inside a PCI-PTS / FIPS 140-3 Level 3 HSM (or AWS KMS CMK). The secret must never exist on persistent disk storage. *(Tested with a mock [moto] only; requires an active AWS KMS key ARN in production).*

### Threat 2: Token Linkability & Topological De-anonymization
- **Vulnerability:** Even if tokens are cryptographic pseudonyms, graph topology itself leaks metadata. If an attacker knows that a specific company pays 5,000 employees on the 1st of every month, an out-degree-5000 star node active on that day can be inferred to be that company.
- **Mitigation Architecture:**
  - 24-hour key rotation breaks longitudinal token linkability: a node on Tuesday has a completely different token on Wednesday, preventing long-term profile accumulation.
  - Thresholding ($\ge \text{INR } 1,000$) eliminates low-value retail noise that facilitates micro-fingerprinting.
- **Finding for Modeling (Phase 09):** In integration testing (`tests/test_phase1.py`), student fee pass-through accounts exhibited non-trivial pass-through velocity ($V_p \approx 0.72$) close to fraudulent mules ($V_p \approx 0.73$). Raw topology alone cannot distinguish student tuition from criminal layering; the multi-feature model must combine $M_{\text{local}}$, dormancy z-score, and counterparty whitelisting (university nodal accounts) to avoid false positives.

### Threat 3: Insider Threat at Central Relay
- **Vulnerability:** An operator running the Central Risk Relay has full access to the temporal multigraph $G_t$.
- **Mitigation Architecture:**
  - Physical database segregation: the central relay does not have network access or credentials to bank-local vaults.
  - Fail-closed schema enforcement: `risk_relay.db` contains zero PII columns.
- **Production Requirement:** Central graph computation should be hosted inside Hardware Confidential Enclaves (Intel SGX or AMD SEV), where memory pages are hardware-encrypted. Central administrators can manage host health without inspecting graph memory.

### Threat 4: Automation Bias & Citizen Grievance Redressal
- **Vulnerability:** Under high alert volumes, bank compliance teams frequently treat automated scores as definitive proof, executing sweeping freezes without human review.
- **Mitigation Architecture:**
  - Status flag `UNCALIBRATED_ADVISORY_ONLY` strictly prevents scores from being displayed as verified probabilities until ECE calibration is proven.
  - RBI Draft KYC Directions (Annex III) SLA tracking enforces a 20-day notice period, 10-day bank resolution SLA, and 30-day LEA response cap.
  - Tamper-evident `grievance_disagreement_log` guarantees citizens a permanent, immutable record of formal dispute submission.

---

## 5. Honest Disclosures: What this Synthetic Prototype Does NOT Protect Against

As an academic research and engineering prototype, CHAKRA-DPI demonstrates the mathematical and architectural feasibility of privacy-preserving fraud velocity tracking. However, stakeholders must acknowledge the boundaries of this prototype:

1. **Software Mock HSM vs Physical Silicon:**
   - This prototype uses `src/token_service/hsm_mock.py` with secrets stored in SQLite. It does **not** protect against root compromise of the host filesystem. Production requires certified HSM appliances.
2. **Side-Channel & Timing Attacks:**
   - Tokenization execution time is not hardened against CPU cache timing or microarchitectural side-channel analysis.
3. **Sybil & Colluding Consortium Members:**
   - If two participating banks collude and exchange their local token maps, they can correlate pseudonymous paths between their customer bases.
4. **Unjoined Bank Laundering:**
   - Non-participating banks (`BANK_D`, `BANK_E`) act as terminal sinks where flow visibility halts. While CHAKRA-DPI records the egress hop, it cannot track sub-layering once funds enter unjoined institutions.
5. **Operating System Memory Dump:**
   - In-memory NetworkX graph structures contain raw HMAC token strings in plaintext RAM. A memory dump of the Python process reveals the active sliding multigraph. Production enclaves are mandatory to eliminate this threat.
6. **Deterministic Demo Keys Predictability:**
   - When simulation demo mode is enabled (`deterministic_demo_keys: true`), Mock HSM derives keys deterministically from the configured seed (`epoch_key = HMAC-SHA256(demo_master_secret, epoch_id)`). Deterministic demo keys are predictable and exist strictly for reproducibility of the synthetic demo and test suite determinism. They must never be used in production environments.

---

## 6. Threat Model Sign-off & Verification Traceability

- **Zero-PII Storage Tests:** `tests/test_phase1.py::test_end_to_end_zero_pii_across_non_bank_stores` (**PASSED**).
- **Dual-Key Rotation & Overlap Tests:** `tests/test_phase1.py::test_hsm_key_rotation_and_overlap_lifecycle` (**PASSED**).
- **Emergency Revocation Fail-Closed Tests:** `tests/test_token_service.py::test_rotation_and_overlap_lifecycle` (**PASSED**).
- **Proportionality & Proportional Lien Verification:** `tests/test_cr02c_regressions.py::test_konnagar_innocent_kirana_branch` (**PASSED**).
