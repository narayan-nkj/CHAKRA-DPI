# CHAKRA-DPI: Requirements Traceability Matrix

**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Governing Specification:** `docs/PRD.md` (Single Source of Truth)  
**Verification Target:** All Functional Requirements (FR-1 to FR-7) and Non-Functional Requirements (NFR-1 to NFR-4)  

---

## 1. Traceability Overview & Scoring Summary

Every requirement specified in `docs/PRD.md` Section 2 is audited below against implementation code files, automated test suites, and documentation artifacts. Each requirement is assigned an honest status:
* **MET:** Fully implemented in code, validated by passing automated unit/integration tests, and documented.
* **PARTIAL:** Implemented with intentional prototype scoping or simulated hardware/legal dependencies, with limitations disclosed.
* **NOT MET:** Not implemented.

| Category | Total Requirements | MET | PARTIAL | NOT MET |
| :--- | :---: | :---: | :---: | :---: |
| **Functional Requirements (FR-1 to FR-7)** | 7 | 6 | 1 | 0 |
| **Non-Functional Requirements (NFR-1 to NFR-4)** | 4 | 4 | 0 | 0 |
| **Total Requirements** | **11** | **10** | **1** | **0** |

---

## 2. Functional Requirements Traceability (FR)

### FR-1: Multi-Bank Synthetic Data Generation
* **PRD Mandate:** Generate IBM AMLSim-style synthetic transaction ledgers for up to 50,000 accounts across 5 simulated banks (3 participating, 2 non-participating) containing normal users, local merchants, and injected fraud rings.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/simulator/generator.py`: Generates 5,000 baseline accounts across Bank A through Bank E with realistic Indian names, baseline Gaussian volume distributions ($\mu_{90\text{d}}, \sigma_{90\text{d}}$), and demographic exclusions.
  * `src/simulator/scenarios.py`: Injects 8 targeted attack and benign patterns: Konnagar ₹5,00,000 scam (5 hops with unjoined Bank D exit), Durga Puja $10\times$ festive surge, student tuition fee pass-through, smurfing funding, and concentrator sweep.
  * `src/simulator/verify_scenarios.py`: Automated bitwise determinism and scenario invariant checker.
* **Verification Tests:**
  * `tests/test_generator.py`: 6 tests validating account distribution, balance non-negativity, and realistic metadata.
  * `tests/test_scenarios.py`: 6 tests validating hop counts, scenario flags, and fund flow conservation.
  * `tests/test_cr02c_regressions.py`: 7 tests validating innocent kirana branch, 4-hop leakage, and Durga Puja balance conservation.
* **Documentation & Reports:**
  * `docs/generated/sim_summary.md`: Detailed synthetic ledger distribution summary.
  * `docs/generated/scenarios.md` & `docs/generated/scenario_verification.md`: Scenario mathematical definitions and verification receipts.
* **Audit Note:** Prototype defaults to 5,000 accounts and 19,819 edges for sub-second test execution; generator scales to 50,000 accounts via configuration parameter in `configs/simulation_v1.yaml`.

---

### FR-2: Bank-Local Privacy & Pseudonymization
* **PRD Mandate:** Provide bank-isolated normalization and derivation of local features. Normalize raw identifiers into epoch-scoped HMAC-SHA-256 tokens using a 24-hour dual-key sliding window.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/bank_local/vault.py`: Strict physical boundary isolation for bank-local databases (`bank_{a..e}.db`). Never exposes customer names or account numbers to central services.
  * `src/bank_local/local_features.py`: Computes $Z_{\text{dormancy}}$ (Eq. 3) and $M_{\text{local}}$ (Eq. 4) locally inside bank firewalls. Emits Pydantic `LocalFeaturePayload` with `extra="forbid"`.
  * `src/token_service/hsm_mock.py`: Manages 256-bit epoch secrets, HMAC-SHA-256 pseudonym generation, 24-hour dual-key sliding overlap window, and emergency key revocation.
* **Verification Tests:**
  * `tests/test_bank_local.py`: 6 tests verifying physical database isolation, cohort fallback for cold-start ($<14$ days), and $M_{\text{local}}$ calculation.
  * `tests/test_token_service.py`: 5 tests asserting zero PII leakage, forward secrecy post-expiry, and emergency revocation latency.
  * `tests/test_e2e.py::test_e2e_zero_pii_leakage_in_central_and_audit`: Deep automated database scan verifying zero account IDs or PII strings across central and audit stores.
* **Documentation & Reports:**
  * `docs/data_dictionary.md`: Cross-boundary schema classifications (Raw PII vs. Pseudonymous Central Relay).
  * `docs/threat_model.md`: STRIDE analysis covering dictionary attacks, key exfiltration, and residual linkability.
* **Audit Note:** Fully met with strict physical SQLite database separation. Key storage uses software mock HSM (`hsm_mock.db`), disclosed in limitations.

---

### FR-3: Temporal Risk & Scoring Engine
* **PRD Mandate:** Ingest cross-bank edge logs to construct an in-memory directed multigraph $G_t = (V, E_t)$. Filter transactions under the statutory threshold ($\ge \text{INR } 1,000$). Output baseline calibrated Logistic Regression scores $p \in [0, 1]$ categorized into advisory bands ($p \ge 0.85$, $0.35 \le p < 0.85$, $p < 0.35$).
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/risk_service/graph_engine.py`: NetworkX directed multigraph with sliding-window time pruning, statutory INR 1,000 threshold filter, Pass-Through Velocity $V_p$ (Eq. 1), Dispersal Entropy $H_{\text{out}}$ (Eq. 2), 2-hop neighbor aggregation, and ego subgraph extraction.
  * `src/risk_service/baseline_model.py`: L2-regularized Logistic Regression fitted strictly on chronological `TRAIN` split with analytical sign constraints ($w_{m_{\text{local}}} \le 0, w_{v_p} \ge 0, w_{z_{\text{dormancy}}} \ge 0$).
  * `src/risk_service/calibration.py`: Univariate Platt Scaling and Isotonic Regression calibration fitted on `VALIDATION` split.
  * `src/risk_service/api.py`: FastAPI service providing `/ingest/edges`, `/score/{target_token}`, `/cases`, `/health`, and `/version`.
* **Verification Tests:**
  * `tests/test_graph_engine.py`: 9 tests verifying hand-calculated $V_p$, entropy formulas, sliding-window eviction, 2-hop aggregation, and edge threshold filtering.
  * `tests/test_baseline_model.py`: 5 tests enforcing sign conventions and feature weight directionality.
  * `tests/test_calibration.py`: 4 tests asserting empirical ECE $\le 0.0500$ on test split.
  * `tests/test_api.py`: 9 tests asserting FastAPI route correctness, input validation, and HTTP 404 on freeze routes.
* **Documentation & Reports:**
  * `docs/api.md`: Complete REST API contract and JSON schemas.
  * `docs/model_card.md`: Model card with test split metrics (ROC-AUC 0.5948, PR-AUC 0.1882, Priority Precision 1.0000, ECE 0.0153).
* **Audit Note:** The model depends heavily on extreme $Z_{\text{dormancy}}$ spikes on this synthetic data (disclosed in `docs/generated/zdormancy_clipping_analysis.md`). Band status is formally tagged `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` under ADR-011.

---

### FR-4: Nodal Officer Review Dashboard
* **PRD Mandate:** Display case evidence including graph sub-structures, signed feature contribution scores, institution coverage ratio (e.g., 3 of 5 banks participating), feed freshness indicators, and human action buttons.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `ui/app.py`: Streamlit multi-view navigation container with minimal toolbar mode and prominent advisory banner.
  * `ui/views/view1_privacy.py`: Scenario & Privacy Boundary Inspector demonstrating dual-pane zero-PII transformation, 24h key rotation inspector, and live zero-PII database audit button.
  * `ui/views/view2_war_room.py`: Nodal Officer War-Room Desk displaying flagship Case `SYN-0042`, signed feature contributions ($C_i = w_i \cdot x_i$), partial network coverage metrics, freshness indicators, and human review decision buttons.
  * `ui/views/view4_eval_lab.py`: Evaluation & Governance Laboratory with interactive probability threshold sliders, Platt calibration curves, and Durga Puja surge stress test.
* **Verification Tests:**
  * `tests/test_ui_smoke.py`: 19 comprehensive UI smoke tests covering view loading, scenario switching, key rotation toggle, PII audit execution, proportionality calculations, and decision submissions.
* **Documentation & Reports:**
  * `docs/ui_guide.md`: Detailed visual guide, operational flowcharts, and screenshot checklists for all 4 views.
* **Audit Note:** All mathematical notations formatted with `st.latex` or plain text. Protected attribute exclusions clearly labeled.

---

### FR-5: Vernacular Notice & RBI Statutory SLA Tracker
* **PRD Mandate:** Generate deterministic, templated customer advisories in English, Bengali, and Hindi. Track the 60-day statutory timeline: Day 0 (Lien Log) $\to$ Day 20 (Customer Notice Window) $\to$ Day 30 (Bank Review Cap) $\to$ Day 60 (LEA Ceiling).
* **Status:** **PARTIAL**
* **Satisfying Code Files:**
  * `src/compliance/notice_engine.py`: Templated multilingual customer advisory generator rendering notices in English, Bengali, and Hindi with surgical disputed lien arithmetic. Exports FIU-IND STR and NCRP incident JSON payloads tagged with `SYNTHETIC - NOT FOR FILING`.
  * `configs/notice_templates/`: Structured JSON templates for English (`en.json`), Bengali (`bn.json`), and Hindi (`hi.json`).
  * `src/compliance/sla_tracker.py`: Cumulative 60-day statutory countdown tracker ($t_0+20\text{d}, t_0+30\text{d}, t_0+60\text{d}$) under RBI Annex III emulation.
  * `ui/views/view3_notices.py`: Vernacular Notice & RBI SLA Desk with language switcher, 60-day timeline slider, export buttons, and customer disagreement log.
* **Verification Tests:**
  * `tests/test_notice_engine.py`: 6 tests verifying notice generation, language switching, surgical lien arithmetic, and regulatory JSON export formatting.
  * `tests/test_sla_tracker.py`: 5 tests validating statutory date calculations, overdue status triggers, and dual-layer database persistence.
* **Documentation & Reports:**
  * `docs/audit_ledger.md`: Specification of notice records and SLA clock event schema.
* **Reason for PARTIAL Status:** The software implementation of the notice engine and SLA countdown is 100% complete and fully tested. However, the statutory references (RBI Draft KYC Directions 2026 Annex III) are simulated legal benchmarks that require formal legal review, and the Bengali/Hindi templates are machine-rendered prototypes that require certified legal and native-speaker review prior to production deployment.

---

### FR-6: Append-Only Hash-Chained Audit Ledger
* **PRD Mandate:** Store every system state transition (`features -> score -> officer decision -> notice generated -> SLA log -> customer disagreement`) in a cryptographic hash-chained audit database.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/compliance/audit_ledger.py`: Implements cryptographic hash chaining:
    $$\text{row\_hash} = \text{SHA256}(\text{prev\_hash} \parallel \text{canonical\_payload})$$
    with a 64-zero genesis block, deterministic sorted JSON serialization, engine-level SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers enforcing immutability, and full `verify_chain()` verification logic.
  * `ui/views/view3_notices.py`: Customer grievance and disagreement submission console with session-state flash confirmation across Streamlit reruns.
* **Verification Tests:**
  * `tests/test_audit_ledger.py`: 7 tests validating genesis block hashing, chain verification on pristine databases, tamper detection on manipulated rows, and SQLite trigger prevention of updates/deletions.
  * `tests/test_e2e.py::test_e2e_konnagar_scam_full_lifecycle`: Asserts `ledger.verify_chain()` returns `(True, [])` at the conclusion of the complete operational flow.
* **Documentation & Reports:**
  * `docs/audit_ledger.md`: Complete cryptographic audit ledger specification, mathematical formulas, and tamper recovery protocols.
* **Audit Note:** Immutability enforced both cryptographically and at the SQLite engine level via triggers.

---

### FR-7: Evaluation & Sensitivity Testing Suite
* **PRD Mandate:** Run automated scripts to benchmark Precision, Recall, PR-AUC, calibration curves, merchant false-alert rates, key rotation sensitivity, and CPU latency percentiles ($p_{50}, p_{95}, p_{99}$).
* **Status:** **MET**
* **Satisfying Code Files:**
  * `eval/evaluate_detection.py`: Pillar 1 detection benchmarks with 1,000 bootstrap confidence intervals and unjoined-bank leakage analysis.
  * `eval/evaluate_fairness.py`: Pillar 2 subgroup evaluations (Durga Puja Kirana merchants, student pass-through, dormant accounts) and surgical livelihood preservation arithmetic.
  * `eval/evaluate_privacy.py`: Pillar 3 key rotation overlap benchmarks, revocation latency, and dictionary attack resilience.
  * `eval/benchmark_cpu.py`: Pillar 4 in-memory vs. full service API latency profiling across 1,000 requests and edge throughput benchmarks.
  * `eval/run_all.py`: Master orchestrator running all 4 pillars and emitting structured reports.
* **Verification Tests:**
  * `tests/test_evaluation.py`: 11 tests verifying detection evaluation, fairness metrics, privacy calculations, and master runner execution.
  * `tests/test_cpu_benchmark.py`: 4 tests asserting strict zero-GPU AST checks, throughput $\ge 10,000$ edges/s, and in-memory latency $\le 10\text{ ms}$.
* **Documentation & Reports:**
  * `docs/generated/eval_report.md`: Master 4-pillar evaluation report.
  * `docs/generated/cpu_benchmark_report.md`: CPU latency ($p_{50}, p_{95}, p_{99}$) and throughput report.
  * `docs/generated/hard_negatives_report.md`: Subgroup fairness evaluation report.
  * `docs/generated/psi_vs_hmac.md`: Comparative cryptographic computation report.
  * `docs/generated/e2e_report.md`: End-to-end integration and scenario verification report.
* **Audit Note:** Benchmarks strictly separate in-memory algorithmic latency ($p_{50} = 0.123\text{ ms}$) from end-to-end service API latency ($p_{50} = 147.2\text{ ms}$).

---

## 3. Non-Functional Requirements Traceability (NFR)

### NFR-1: Privacy Transparency & Residual Linkability
* **PRD Mandate:** Treat tokens as strictly pseudonymous, explicitly documenting residual metadata linkability and providing comparative benchmarks against Private Set Intersection (PSI).
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/token_service/hsm_mock.py`: Pseudonymous HMAC implementation with epoch scoping.
  * `src/token_service/psi_benchmark.py`: Empirical computation and latency benchmark of Diffie-Hellman Private Set Intersection (DH-PSI) vs. HMAC across set sizes $N \in [1000, 50000]$.
* **Verification Tests:**
  * `tests/test_psi_benchmark.py`: 4 tests validating PSI intersection correctness, commutative modular exponentiation properties, and execution timing.
* **Documentation & Reports:**
  * `docs/threat_model.md`: Exhaustive STRIDE threat model detailing Threat 2 (metadata correlation & graph isomorphism) and Threat 5 (central insider eavesdropping).
  * `docs/generated/psi_vs_hmac.md`: Published comparison showing HMAC $12,700\times$ faster than DH-PSI on CPU, with clear documentation of privacy trade-offs.
* **Audit Note:** The term "anonymous" is strictly banned; tokens are documented as pseudonymous across all UI, docs, and code.

---

### NFR-2: Algorithmic Fairness & Demographic Exclusion
* **PRD Mandate:** Exclude all protected demographic indicators (gender, religion, caste, language, location) from feature vectors.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/bank_local/local_features.py`: Feature extractor strictly computes transaction-derived metrics ($Z_{\text{dormancy}}, M_{\text{local}}$).
  * `src/risk_service/graph_engine.py`: Graph features strictly compute topological flow metrics ($V_p, H_{\text{out}}, H_{\text{in}}$).
  * `src/risk_service/explainer.py`: `assert_no_protected_attributes()` function validates that feature names and payloads contain zero demographic keywords.
* **Verification Tests:**
  * `tests/test_explainer.py::test_assert_no_protected_attributes`: Verifies that introducing protected attributes raises `ValueError`.
  * `tests/test_baseline_model.py`: Asserts model feature list contains only `['v_p', 'h_out', 'z_dormancy', 'm_local']`.
* **Documentation & Reports:**
  * `docs/model_card.md` Section 3: Demographic attribute blocklist and fairness policy documentation.
* **Audit Note:** Enforced via automated unit tests and runtime Pydantic validations.

---

### NFR-3: Explainability & Linear Additive Decomposition
* **PRD Mandate:** Ensure all recommendations include signed feature contribution breakdowns and data freshness metrics.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/risk_service/explainer.py`: Decomposes raw logit linearly:
    $$\text{logit}(u) = b + \sum_{i=1}^M C_i, \quad \text{where } C_i = w_i \cdot \frac{x_i - \mu_i}{\sigma_i}$$
    Generates standardized `ReasonCode` objects (`RC_HIGH_PASS_THROUGH_VELOCITY`, `RC_DORMANCY_SPIKE`, `RC_LOCAL_MERCHANT_PROTECTION`, `RC_BASELINE_NORMAL_ACTIVITY`).
  * `src/risk_service/api.py`: Exposes `feature_contributions`, `feature_values`, and `intercept` in API responses, alongside `participating_banks_count` and `stale_feed_flag`.
  * `ui/views/view2_war_room.py`: Visualizes signed feature contribution cards with LaTeX mathematical formulas and data freshness indicators.
* **Verification Tests:**
  * `tests/test_explainer.py`: 4 tests verifying contribution summation to raw logit and reason code generation.
  * `tests/test_api.py::test_score_endpoint`: Verifies presence and structure of `feature_contributions` and reason codes.
* **Documentation & Reports:**
  * `docs/model_card.md` Section 4: Explainability mechanism specification.
* **Audit Note:** Linear additive formulation enables human nodal officers to verify exact drivers behind risk determinations.

---

### NFR-4: CPU-First / Zero GPU Dependency
* **PRD Mandate:** Require zero GPU hardware; execute complete generation, graph traversal, scoring, and UI rendering on standard multi-core laptop CPUs.
* **Status:** **MET**
* **Satisfying Code Files:**
  * Entire repository: Written strictly using standard library, `numpy`, `pandas`, `scipy`, `networkx`, `scikit-learn`, `fastapi`, and `streamlit`. Zero imports of `torch`, `cuda`, `cupy`, `tensorflow`, or `jax`.
  * `eval/benchmark_cpu.py`: Performs automated AST inspection across all Python files in `src/` and `eval/` to verify zero GPU dependencies.
  * `Dockerfile`: Built upon `python:3.12-slim` with zero CUDA libraries; multi-stage arm64/amd64 CPU image.
* **Verification Tests:**
  * `tests/test_cpu_benchmark.py::test_zero_gpu_imports_in_source_tree`: Passes with zero GPU imports found across 100% of source files.
  * `tests/test_e2e.py::test_e2e_docker_compose_lifecycle`: Verifies containerized build, healthcheck, and execution on CPU.
* **Documentation & Reports:**
  * `docs/generated/cpu_benchmark_report.md`: Documents full CPU hardware profile (Apple M5, 10 cores) and throughput/latency figures.
* **Audit Note:** Tested and verified on standard laptop hardware without external accelerator dependencies.

---

## 4. Optional Cloud Integration Traceability (AWS S3 & AWS KMS)

### AWS-1: Tamper-Evident Cloud Audit Archival (Amazon S3)
* **Objective:** Enable optional, non-blocking append-only archival of cryptographically hash-chained compliance receipts in Amazon S3, with zero customer PII and independent local chain verification.
* **Status:** **MET** (Default: Disabled, Offline-First)
* **Satisfying Code Files:**
  * `src/aws_sync.py`: Asynchronous persistent outbox queue (`data/aws_outbox/`), strict privacy whitelist validation, non-blocking background drain worker, S3 append-only key mapping.
  * `src/compliance/audit_ledger.py` & `src/compliance/notice_engine.py`: Receipt generation hooks for decisions, statutory notices, SLA transitions, and grievances.
  * `scripts/aws_verify_archive.py`: Independent CLI auditing S3 hash chains against local SQLite ledgers.
* **Verification Tests:**
  * `tests/test_aws_sync.py` (4 tests) & `tests/test_aws_audit_archive.py` (4 tests): S3 receipt sync, schema compliance, zero forbidden keys, tamper detection, and zero PII leakage under `moto`.
* **Documentation:** `docs/aws_integration.md` Section 1–2 & 4.

---

### AWS-2: Verified Model Artifact Backup & Restore (Amazon S3)
* **Objective:** Provide opportunistic S3 model backup (`baseline_lr.json`) and cryptographic pre-write SHA-256 verified restore on startup.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/aws_sync.py`: `backup_model_artifact()` and `restore_model_artifact()` functions.
  * `src/risk_service/api.py`: RiskServiceManager startup hooks for verified cloud restore and backup.
* **Verification Tests:**
  * `tests/test_aws_model_backup.py` (4 tests): Upload to mock S3, cold restore upon local deletion, corrupted remote weight rejection.
* **Documentation:** `docs/aws_integration.md` Section 1.

---

### AWS-3: FIPS 140-3 Hardware Envelope Encryption (AWS KMS)
* **Objective:** Provide optional envelope encryption for rotating epoch token secrets via AWS KMS Customer Master Keys (CMK), storing only encrypted data keys on disk and failing closed on decryption failure.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `src/token_service/hsm_mock.py`: `kms:GenerateDataKey` on epoch creation, `kms:Decrypt` on restart, in-memory volatile key caching, fail-closed handling, and audit logging to `kms_access_logs`.
* **Verification Tests:**
  * `tests/test_aws_kms.py` (4 tests): Data key generation, deterministic tokenization, restart decryption, fail-closed rejection on corrupted ciphertext, and offline untouched mode.
* **Documentation:** `docs/aws_integration.md` Section 3, `docs/privacy_notes.md` Section 6, `docs/threat_model.md` Threat 1.

---

### AWS-4: Dashboard Cloud Status Telemetry
* **Objective:** Display institutional cloud status in Streamlit sidebar with color-blind-safe badges and on-demand cloud archive verification.
* **Status:** **MET**
* **Satisfying Code Files:**
  * `ui/components/aws_status.py`: Sidebar widget displaying "AWS: not configured (local mode)", "AWS: Connected", or "AWS: Local Fallback", region, shortened bucket name, outbox count, and verifier expander.
  * `ui/app.py`: Integrated below System Telemetry.
* **Verification Tests:**
  * `tests/test_ui_smoke.py::test_ui_aws_status_*` (2 tests): UI rendering of disabled and connected badges.
* **Documentation:** `docs/aws_integration.md` Section 1.

