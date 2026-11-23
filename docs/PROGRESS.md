# CHAKRA-DPI: Master Progress Schedule & Tracking

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Track:** Seva First Innovation Challenge (SFIC) 2026 – Eastern Region (Junior / Undergraduate)  
**Application ID:** `SFIC-WB-3789`  
**Master Plan Reference:** `docs/PRD.md` (Single Source of Truth; Sequencing tracked in `docs/PROGRESS.md`)  
**Last Updated:** 2026-11-22  

---

## 1. Foundation Readiness Checklist (Ready for Day 8: `graph_engine.py`)

As of **2026-11-22** (Post CR02-D Foundation Rebuild), all core simulation, math, cryptography, and privacy guarantees have been validated clean:

| # | Readiness Criterion | Verification Scope | Status | Evidence / Test Anchor |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **Conservation** | Whole-dataset balance conservation: sender debit == receiver credit, inward mirror records present, zero negative balances. | **PASS** | `test_cross_bank_conservation_and_non_negative_balances`, `test_whole_dataset_conservation_and_inward_records` |
| 2 | **Edge Deduplication** | Deterministic HMAC edge IDs from canonical txn IDs; idempotent insertion into `pseudonymous_edges` without degree inflation. | **PASS** | `test_edge_deduplication_idempotent` |
| 3 | **Token Resolution** | Participating bank local vaults store tokens for both sender and receiver accounts; reverse lookup succeeds. | **PASS** | `test_receiver_local_token_map_reverse_lookup` |
| 4 | **Holding Time ($\tau_{\text{hold}}$)** | Delta-t measured from most recent inbound credit timestamp (`last_in_ts`). Validated against rapid mules, students, and merchants. | **PASS** | `test_last_in_ts_holding_time_hand_computed`, `docs/generated/scenario_verification.md` |
| 5 | **$M_{\text{local}}$ Protection** | Composite score correctly clamps $S_{\text{sweep}} \in [0, 1]$ without double-counting; dormant mules default to $M_{\text{local}} \le 0.20$. | **PASS** | `test_s_sweep_no_double_counting_and_clamped`, `test_dormant_account_low_m_local` |
| 6 | **Scenario Conformance** | Konnagar 5-hop scam (SYN-0042) + Rs 2,500 innocent kirana, 4-hop leakage, smurfing funding, concentrator sweep, Durga Puja balance. | **PASS** | `test_cr02c_regressions.py` (7 tests), `docs/generated/scenario_verification.md` |
| 7 | **Tests Green** | 48/48 tests passing across unit, regression, and schema test modules with zero weakened assertions. | **PASS** | `pytest tests/ -v` (48 passed) |
| 8 | **Zero PII Leakage** | Automated deep scan finds zero account IDs (`ACC_BANK_*`), synthetic names, or raw balances in central, KMS, or audit DBs. | **PASS** | `test_zero_pii_leakage_in_central_and_audit_stores`, CR02-D automated PII scanner |
| 9 | **Bitwise Determinism** | 2-pass generation with `seed=42` produces identical SHA-256 hashes across all DB SQL dumps and ground-truth CSVs. | **PASS** | CR02-D bitwise verification script (`seed=42`) |

---

## 2. Master Milestone Summary

* **Phase 1 (Days 1–10):** Foundations & Synthetic Pipeline (Storage, Simulation, HSM Mock, PSI, Graph Engine, Threat Model)
* **Phase 2 (Days 11–20):** Modeling, Risk API & Compliance Engine (Splits, LR Baseline, Calibration, Explainer, API, Notices, SLA, Ledger, Evaluation)
* **Phase 3 (Days 21–30):** War-Room Dashboard, Benchmarking & Final Packaging (Streamlit UI, CPU Benchmarks, Docker, E2E Tests, Docs, Video Script, Submission)

---

## 3. Phase-by-Phase Execution Tracker

| Phase / Step ID | Guide Day | Description / Task | Target Deliverables | Status | Notes / Execution Log |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Phase 01** | Day 1 | Environment setup, folder architecture, YAML configs, isolated SQLite schema | `configs/simulation_v1.yaml`, `configs/features_v1.yaml`, `src/init_dbs.py`, `docs/data_dictionary.md`, 4 DBs | **COMPLETE** | 7/7 tests passed in `test_phase1_schema.py`. Zero PII columns in central/audit DBs. Append-only triggers & FKs verified. (2026-11-22) |
| **Phase 02** | Day 2 | Synthetic accounts & normal transaction flow generator | `src/simulator/generator.py`, `docs/generated/sim_summary.md` | **COMPLETE** | 13/13 tests passed in test suite. Deterministic AMLSim normal generator instantiated across 5 banks (28k+ txns). Zero cross-bank PII leakage. (2026-11-22) |
| **Phase 03** | Day 3 | Fraud & stress scenario generators | `src/simulator/scenarios.py`, `docs/generated/scenarios.md` | **COMPLETE** | 8 composable scenarios (Konnagar scam, Puja surge, student pass-through, smurfing, etc.). Ground truth in data/ground_truth/labels.csv. (2026-11-22) |
| **Phase 04** | Day 4 | Transaction generation pipeline & log sanity verification | `src/simulator/verify_scenarios.py`, `docs/generated/scenario_verification.md` | **COMPLETE** | 19/19 tests passed. Verified hold times (mules vs students vs merchants) & YAML parameter matching. (2026-11-22) |
| **Phase 05** | Day 5 | Bank-local feature extractor ($Z_{\text{dormancy}}, M_{\text{local}}$) | `src/bank_local/vault.py`, `src/bank_local/local_features.py` | **COMPLETE** | 25/25 tests passed. BankVault physical isolation & LocalFeaturePayload fail-closed Pydantic whitelist verified. (2026-11-22) |
| **Phase 06** | Day 6 | Mock HSM / Token Service (HMAC-SHA256, 24h key rotation) | `src/token_service/hsm_mock.py`, `docs/privacy_notes.md` | **COMPLETE** | 30/30 tests passed. Mandatory zero PII leak audit passed. 24h key rotation, rate limiting, and edge pipeline operational. (2026-11-22) |
| **Phase 07** | Day 7 | PSI benchmark module for comparative compute cost analysis | `src/token_service/psi_benchmark.py`, `docs/generated/psi_vs_hmac.md` | **COMPLETE** | 34/34 tests passed. Empirical lab completed (1k..50k IDs). DH-PSI vs HMAC trade-offs documented with Plotly dataset. (2026-11-22) |
| **CR02-A** | Refactor | Repository hygiene, security untracking, PRD single source of truth, Python 3.12 | `.gitignore`, `scripts/check_links.py`, `pyproject.toml`, `.python-version` | **COMPLETE** | Untracked CLAUDE.md, 3 presentation PDFs, ground truth CSVs. Removed EXECUTION_GUIDE.md. Rebuilt .venv with Python 3.12. (2026-11-22) |
| **CR02-B** | Fix | P0 data and math bug fixes (inward clearing, edge dedup, holding time, S_sweep, dormant M_local) | `src/simulator/generator.py`, `src/token_service/hsm_mock.py`, `src/bank_local/local_features.py`, `tests/test_cr02b_regressions.py` | **COMPLETE** | 7/7 regression tests passed (41/41 total suite). Fixed balance conservation, deterministic edge_id, reverse token lookup, delta_t holding time, S_sweep deduplication, and dormant mule protection suppression. (2026-11-22) |
| **CR02-C** | Fix | P1 scenario archetypes and crypto fixes (innocent kirana, 4-hop leakage, smurfing inflow, concentrator sweep, Puja balance, sliding overlap, RFC2409 prime) | `src/simulator/scenarios.py`, `src/token_service/hsm_mock.py`, `src/token_service/psi_benchmark.py`, `tests/test_cr02c_regressions.py` | **COMPLETE** | 7/7 regression tests passed (48/48 total suite). Implemented innocent kirana branch, 4-hop unjoined leakage, smurfing prior inflow with sub-threshold amounts, concentrator onward sweep, festival balance conservation, sliding 24h key rotation overlap, and RFC 2409 Oakley Group 2 constant verification. (2026-11-22) |
| **CR02-D** | Rebuild | Regenerate clean foundation, edge ingestion, verification reports, determinism validation | `src/simulator/scenarios.py`, `src/token_service/hsm_mock.py`, `src/simulator/verify_scenarios.py`, `docs/generated/` | **COMPLETE** | Clean DB reset, 5,000 accounts regenerated, 19,819 edges ingested, 48/48 tests green, 100% bitwise determinism verified, zero-PII confirmed, hold-time distributions documented. (2026-11-22) |
| **Phase 07B** | Day 10 | Phase 1 integration tests & comprehensive threat model | `tests/test_phase1.py`, `docs/threat_model.md` | **COMPLETE** | 61/61 tests passed (4/4 in test_phase1.py). Verified end-to-end integration: generator -> vaults -> local features -> HSM tokenization -> central risk relay -> temporal graph -> velocity contrast (Konnagar mule > Durga Puja merchant; student <= mule). Published docs/threat_model.md with STRIDE analysis. (2026-11-22) |
| **Phase 08** | Days 8–9 | Temporal Graph Engine ($V_p$ velocity, $H_{\text{entropy}}$, 2-hop aggregation) | `src/risk_service/graph_engine.py` | **COMPLETE** | 57/57 tests passed (9/9 in test_graph_engine.py). Implemented sliding-window NetworkX MultiDiGraph, $V_p$ (Eq 1), $H_{\text{out}}/H_{\text{in}}$ (Eq 2), 2-hop aggregation, ego subgraph extraction, and INR 1,000 threshold filter. 513k edges/sec throughput. (2026-11-22) |
| **Phase 08A** | Day 11 | Chronological train/validation/test dataset splits | `src/risk_service/dataset.py`, `data/splits/` | **COMPLETE** | 66/66 tests passed (5/5 in test_splits.py). Built leakage-free chronological splits (Train 60%, Val 20%, Test 20%) with zero shuffling. Enforced fraud ring atomicity. Generated Parquet/CSV artifacts with split version hash `1090413570a2138e`. Published docs/generated/splits.md. (2026-11-22) |
| **Phase 09** | Day 12 | Baseline risk scoring model (Rule baseline & Regularized LR) | `src/risk_service/baseline_model.py`, `tests/test_baseline_model.py` | **COMPLETE** | 71/71 tests passed (5/5 in test_baseline_model.py). Trained L2-regularized Logistic Regression strictly on TRAIN split with sign convention enforced ($w_{m_{\text{local}}} \le 0$). ROC-AUC 0.9528 (train), 0.7966 (test). Model saved to data/models/baseline_lr.json. (2026-11-22) |
| **Phase 10** | Day 13 | Probabilistic model calibration (Platt Scaling / Isotonic) | `src/risk_service/calibration.py`, `docs/generated/calibration/` | **COMPLETE** | 75/75 tests passed (4/4 in test_calibration.py). Fitted Platt & Isotonic on VALIDATION split, evaluated on TEST split. Platt achieved Test ECE 0.0022 <= 0.0500 threshold. Exported curves PNG & metrics JSON. Updated features_v1.yaml to CALIBRATED_UNVERIFIED_ADVISORY_ONLY per ADR-011. (2026-11-22) |
| **Phase 11** | Day 14 | Explainability module ($w_i \cdot x_i$), reason codes & hard negative check | `src/risk_service/explainer.py`, `docs/model_card.md`, `tests/test_explainer.py` | **COMPLETE** | 79/79 tests passed (4/4 in test_explainer.py). Implemented signed feature contributions with separate intercept, reason codes, and NFR protected attribute blocklist enforcement. Evaluated Durga Puja merchants (0.0% false alert rate) and student pass-through. Published model card skeleton and docs/generated/hard_negatives_report.md. (2026-11-22) |
| **Phase 12** | Day 15 | Central Risk Relay FastAPI service | `src/risk_service/api.py`, `docs/api.md`, `tests/test_api.py` | **COMPLETE** | 88/88 tests passed (9/9 in test_api.py). Implemented /ingest/edges, /score/{target_token}, /cases, /cases/{case_id}, /health, /version. Enforced boundary validation (HTTP 422 on raw PII), provenance coverage ratio, feed freshness, and blind spot warnings. Konnagar mule yields SYN-0042 in PRIORITY band; Durga Puja merchant in NO_ELEVATED_ALERT. All responses carry advisory_only: true and statutory disclaimer. Zero freeze/lien routes (HTTP 404). (2026-11-22) |
| **Phase 13** | Day 16 | Vernacular notice generator (EN, BN, HI) + NCRP/STR JSON | `src/compliance/notice_engine.py`, `configs/notice_templates/`, `tests/test_notice_engine.py` | **COMPLETE** | 6/6 tests passed. Implemented multi-lingual templated notices (EN, BN, HI) with certified legal & native-speaker review warnings for BN/HI. Proportional lien math display (₹85k balance, ₹2.5k lien, ₹82.5k unrestricted). FIU-IND STR & NCRP JSON with SYNTHETIC - NOT FOR FILING marker. Hash-chained audit logging. (2026-11-22) |
| **Phase 14** | Day 17 | RBI statutory SLA tracker (20d notice + 10d bank + 30d LEA cap) | `src/compliance/sla_tracker.py`, `tests/test_sla_tracker.py`, ADR-013 | **COMPLETE** | 5/5 tests passed. Implemented cumulative RBI Annex III statutory countdowns ($t_0+20\text{d}, t_0+30\text{d}, t_0+60\text{d}$), dynamic stage evaluation, expiration detection, and dual-layer persistence (SQLite + AuditLedger). (2026-11-22) |
| **Phase 15** | Day 18 | Append-only SHA-256 hash-chained audit ledger | `src/compliance/audit_ledger.py`, `docs/audit_ledger.md`, `tests/test_audit_ledger.py` | **COMPLETE** | 7/7 tests passed. Implemented tamper-evident cryptographic hash chaining: $\text{SHA256}(\text{prev\_hash} \parallel \text{canonical\_payload})$, fixed genesis block (`0`*64), canonical sorted JSON, engine-level SQLite UPDATE/DELETE triggers, and full verify_chain audit tool. (2026-11-22) |
| **Phase 16** | Day 19 | Pillar 1 & 2 evaluation (Detection & Fairness / Proportionality) | `eval/evaluate_detection.py`, `eval/evaluate_fairness.py`, `eval/run_all.py`, `docs/generated/eval_report.md` | **COMPLETE** | 7/7 tests passed in test_evaluation.py (113/113 total suite). Evaluated test split with 1,000 bootstrap CIs. Benchmarked with/without unjoined banks (D, E). 0.0% false priority alerts on 350+ Durga Puja merchants; 4.0% review rate on student fee pass-through; 100% recall on awakening dispersal mules. Preserved 97.14% of innocent citizen livelihood funds under proportional liens. (2026-11-22) |
| **Phase 17** | Day 20 | Pillar 3 Privacy evaluation & Model Card publication | `eval/evaluate_privacy.py`, `docs/model_card.md`, `docs/generated/eval_report.md` | **COMPLETE** | Evaluated token linkability vs 24h overlap, emergency key revocation (<0.55ms latency), 0.0% dictionary attack success without key, and metadata k-anonymity. Finalized model_card.md with real measured metrics, limitations, and explicit automated freezing prohibition. (2026-11-22) |
| **Phase 18** | Days 21–24 | Streamlit Nodal Officer War-Room Dashboard (Pages 1–4) | `ui/app.py`, `ui/views/view1_privacy.py`, `ui/views/view2_war_room.py`, `ui/views/view3_notices.py`, `ui/views/view4_eval_lab.py`, `ui/data_service.py`, `tests/test_ui_smoke.py`, `docs/ui_guide.md` | **COMPLETE** | 19/19 UI smoke tests passed. Delivered all 4 war-room consoles: View 1 (Scenario & Privacy Boundary Inspector with live Zero-PII scan & 24h key rotation inspector), View 2 (Nodal Officer War-Room Desk with case triage, signed feature contributions, and surgical proportionality calculator), View 3 (Vernacular Notice & Statutory SLA Desk with EN/BN/HI letters, 60-day clock simulation slider, export desk, and hash-chain grievance log with session-state flash confirmation across rerun, ADR-015), and View 4 (Evaluation & Governance Laboratory with interactive threshold sliders, Platt/Isotonic calibration curves, Durga Puja 15x stress test, PSI vs HMAC benchmarks, and constitutional guardrails). (2026-11-23) |
| **Phase 19** | Day 25 | CPU latency & throughput benchmarking ($p_{50}, p_{95}, p_{99}$) | `eval/benchmark_cpu.py`, `eval/run_all.py`, `tests/test_cpu_benchmark.py`, `docs/generated/cpu_benchmark_report.md`, `docs/generated/evaluation/cpu_benchmark.json` | **COMPLETE** | 4/4 benchmark tests passed (140/140 total suite). Verified strict Zero-GPU AST invariant across src/ and eval/. Measured ingestion throughput of 219,302–275,876 edges/s (21x–27x target). Measured end-to-end scoring latency across 1,000 requests ($p_{50}=0.1232\text{ms}, p_{95}=0.1474\text{ms}, p_{99}=0.1651\text{ms} \le 10\text{ms}$). Exported markdown report and JSON summary, integrated into eval/run_all.py and View 4 dashboard. Logged ADR-014. (2026-11-23) |
| **Phase 19A** | Day 26 | Docker containerization & orchestration | `Dockerfile`, `docker-compose.yml` | NOT STARTED | Multi-container setup for reproducible deploy |
| **Phase 19B** | Day 27 | End-to-end integration tests & automated validation | `tests/test_e2e.py` | NOT STARTED | Full system workflow test from scam to SLA |
| **Phase 19C** | Day 28 | Comprehensive README, architecture docs & traceability | `README.md`, `docs/traceability_matrix.md` | NOT STARTED | Traceability against all PRD requirements |
| **Phase 19D** | Day 29 | 3-minute demonstration video script & storyboard | `docs/demo_video_script.md` | NOT STARTED | Demo narrative covering Konnagar & Puja surge |
| **Phase 19E** | Day 30 | Repository submission checklist & final artifact audit | `docs/submission_checklist.md`, release build | NOT STARTED | Final quality gate for SFIC 2026 submission |

---

## 3. PRD Phase 1 Checkpoint & Deliverables Audit

Governed by `docs/PRD.md` Section 9 (*Phase 1: Foundations, Days 1–10*).

| Mandatory PRD Phase 1 Deliverable | Target Requirement | Current Implementation Status | Verification Evidence / Deliverable Artifact |
| :--- | :--- | :--- | :--- |
| **Monorepo & Physical Storage Schemas** | 4 physically isolated SQLite databases with zero shared storage | **MET (100%)** | `data/banks/bank_{a..e}.db`, `data/kms/hsm_mock.db`, `data/central/risk_relay.db`, `data/audit/compliance_ledger.db`. Implemented in `src/init_dbs.py`. |
| **Multi-Bank Synthetic Generator** | 5 banks, realistic Indian names, normal distributions, AMLSim dynamics | **MET (100%)** | `src/simulator/generator.py` generates retail, kirana, student, and nodal accounts. Documented in `docs/generated/sim_summary.md`. |
| **Targeted Scenario Generators** | Konnagar ₹5L scam (5 hops, BANK_D exit), Durga Puja 10x surge, student pass-through | **MET (100%)** | `src/simulator/scenarios.py` with 8 composable scenarios. Documented in `docs/generated/scenarios.md` & verified in `docs/generated/scenario_verification.md`. |
| **Bank-Local Feature Extractor** | $Z_{\text{dormancy}}$, $M_{\text{local}}$, cold-start cohort fallback, fail-closed payload | **MET (100%)** | `src/bank_local/vault.py` (physical boundary) & `src/bank_local/local_features.py` (`LocalFeaturePayload` Pydantic model with `extra="forbid"`). |
| **Passing Tests for Zero PII Leakage** | Exhaustive scan asserting no raw account IDs, names, or balances in central/audit DBs | **MET (100%)** | `tests/test_token_service.py::test_zero_pii_leakage_in_central_and_audit_stores` PASSED across all tables and columns. |
| **Passing Tests for HMAC Key Rotation** | 24-hour dual-key sliding overlap window, expiry, and emergency revocation | **MET (100%)** | `tests/test_token_service.py::test_rotation_and_overlap_lifecycle` PASSED. Mock HSM audit logs recorded in `kms_access_logs`. |
| **Data Dictionary Finalized** | Complete documentation of all tables, columns, and privacy boundary sides | **MET (100%)** | Finalized in `docs/data_dictionary.md` covering all 4 databases, ground truth, and boundary payloads. |
| **Comparative Compute Lab (PSI vs HMAC)** | Empirical benchmarks on sizes 1k, 5k, 10k, 50k with trade-off analysis | **MET (100%)** | Implemented in `src/token_service/psi_benchmark.py`. Published in `docs/generated/psi_vs_hmac.md` and `docs/generated/psi_vs_hmac.json`. |
| **Temporal Graph Engine (NetworkX)** | In-memory sliding multigraph, $V_p$ velocity, $H_{\text{entropy}}$, 2-hop aggregation, ego subgraph extraction | **MET (100%)** | Implemented in `src/risk_service/graph_engine.py`, verified in `tests/test_graph_engine.py` (9 tests passed). 513k edges/sec throughput. ADR-010 logged. |
| **Comprehensive Threat Model** | STRIDE taxonomy covering key compromise, token linkability, central insider, unjoined banks, automation bias | **MET (100%)** | Finalized in `docs/threat_model.md` analyzing 9 mandatory threats, existing mitigations, residual risks, and production requirements. |
| **Phase 1 End-to-End Integration Test** | Automated pipeline verification from synthetic data to local features, HSM mock, graph velocity, and zero PII | **MET (100%)** | Implemented in `tests/test_phase1.py` (4/4 passed). Validated $V_{p,\text{mule}} > V_{p,\text{merchant}}$ and $V_{p,\text{student}} \le V_{p,\text{mule}}$. |

> [!IMPORTANT]
> **PRD Phase 1 Milestone Verdict:** **100% COMPLETE & VERIFIED.** All foundational storage schemas, generators, scenarios, mock HSM token services, local feature extractors, temporal graph engines, threat models, and integration tests are operational with 61/61 tests green. Ready for Phase 2: Modeling, Risk API & Compliance Engine.

---

## 4. PRD Phase 2 Checkpoint & Deliverables Audit

Governed by `docs/PRD.md` Section 9 (*Phase 2: Core Scoring & Compliance, Days 11–20*).

| Mandatory PRD Phase 2 Deliverable | Target Requirement | Current Implementation Status | Verification Evidence / Deliverable Artifact |
| :--- | :--- | :--- | :--- |
| **Leakage-Free Chronological Splits** | Train 60%, Val 20%, Test 20% by time; fraud ring atomicity; future edge anti-leakage invariants | **MET (100%)** | `src/risk_service/dataset.py`, `data/splits/`, `docs/generated/splits.md`. 5/5 tests passed in `test_splits.py`. Split hash: `1090413570a2138e`. |
| **Baseline Risk Scoring Model** | L2-regularized Logistic Regression trained strictly on TRAIN split with sign convention ($w_{m_{\text{local}}} \le 0$) | **MET (100%)** | `src/risk_service/baseline_model.py`, `data/models/baseline_lr.json`. 5/5 tests passed in `test_baseline_model.py`. ROC-AUC: 0.9528 (train), 0.7966 (test). |
| **Probabilistic Calibration Layer** | Platt & Isotonic calibration on VAL; Test ECE $\le 0.0500$ acceptance threshold | **MET (100%)** | `src/risk_service/calibration.py`, `docs/generated/calibration/`. Test ECE: **$0.0153 \le 0.0500$** (Platt chosen). ADR-011 logged. 4/4 tests passed in `test_calibration.py`. |
| **Risk Explainer & Reason Codes** | Signed contributions $C_i = w_i \cdot x_i$, isolated intercept, NFR demographic blocklist enforcement | **MET (100%)** | `src/risk_service/explainer.py`, `tests/test_explainer.py` (4/4 passed). Evaluated Durga Puja (0.0% false alert) and student pass-through. |
| **Central Risk Relay FastAPI Service** | `/ingest/edges`, `/score/{target_token}`, `/cases`, provenance coverage ratio, blind spot warnings, zero freeze routes | **MET (100%)** | `src/risk_service/api.py`, `docs/api.md`, `tests/test_api.py` (9/9 passed). Advisory-only invariants & HTTP 404 on freeze/lien routes verified. |
| **Multi-Lingual Notice Engine** | Deterministic EN, BN, HI templates, legal review warnings on BN/HI, surgical proportional lien math | **MET (100%)** | `src/compliance/notice_engine.py`, `configs/notice_templates/`, `tests/test_notice_engine.py` (6/6 passed). FIU-IND STR & NCRP JSON generated. |
| **RBI Statutory SLA Tracker** | 60-day statutory countdown ($t_0+20\text{d}$ customer, $t_0+30\text{d}$ bank, $t_0+60\text{d}$ LEA cap), expiration alerts | **MET (100%)** | `src/compliance/sla_tracker.py`, `tests/test_sla_tracker.py` (5/5 passed), ADR-013 logged. Transitions recorded in audit ledger. |
| **Cryptographic Audit Ledger** | Append-only SHA-256 hash chaining: $\text{SHA256}(\text{prev\_hash} \parallel \text{canonical\_payload})$, SQLite abort triggers | **MET (100%)** | `src/compliance/audit_ledger.py`, `docs/audit_ledger.md`, `tests/test_audit_ledger.py` (7/7 passed). Immutability & verify_chain verified. |
| **Pillar 1 & 2 Empirical Evaluation** | Chronological test split metrics, 1,000 bootstrap CIs, unjoined bank blind spot analysis, hard negative false alert rates | **MET (100%)** | `eval/evaluate_detection.py`, `eval/evaluate_fairness.py`, `docs/generated/evaluation/`. 100% precision on priority alerts, 0.0% false alerts on Puja merchants. |
| **Pillar 3 Privacy & Final Model Card** | Linkability vs 24h overlap, sub-millisecond revocation (<0.55ms), dictionary resistance, metadata k-anonymity, model card | **MET (100%)** | `eval/evaluate_privacy.py`, `eval/run_all.py`, `docs/model_card.md`, `docs/generated/eval_report.md`. Forward secrecy and explicit freezing ban codified. |

> [!IMPORTANT]
> **PRD Phase 2 Milestone Verdict:** **100% COMPLETE & VERIFIED.** All core scoring, probabilistic calibration, explainability, FastAPI risk endpoints, compliance engines (Vernacular notices, SLA tracker, cryptographic ledger), and Pillars 1–3 evaluation benchmarks are operational with 113/113 automated tests green. Model Card finalized under FAT* standards. System is ready for Phase 3: War-Room Dashboard, Benchmarking & Final Packaging.

---

## 5. Execution Status Legend
* **NOT STARTED:** Pending previous phase completion.
* **IN PROGRESS:** Active engineering or verification turn.
* **BLOCKED:** Waiting for conflict resolution or external dependency.
* **COMPLETE:** Verified by Phase Close Protocol (automated tests passed, isolation checked, audit verified).
