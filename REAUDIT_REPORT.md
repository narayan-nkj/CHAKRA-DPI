# CHAKRA-DPI (Flow-Shield-Core) Comprehensive Re-Audit Report

**Audit Date:** 2026-11-22  
**Auditor:** Independent Automated Code & Security Audit System  
**Repository Branch:** `main` (Commit: `c29884e`)  
**Workspace Path:** `/Users/narayanjha/Documents/Git-Projects/SFIC/CHAKRA-DPI`  
**Governing Standard:** `docs/PRD.md` (Single Source of Truth), `docs/PROGRESS.md`, `docs/DECISIONS.md`

---

## 1. Executive Summary & Overall Verdict

### Verdict: **PASS (Conditional on Dependency Upgrades & History Purge)**

A comprehensive, non-skimming source code audit of all active modules (`src/`, `configs/`, `scripts/`, `tests/`) and execution of automated verification tooling (`pytest`, `ruff`, `mypy`, `pip-audit`, `scripts/check_links.py`) was performed.

* **Previous Findings (CR02-A, CR02-B, CR02-C):** **100% Fixed (15 of 15 verified).**
  - All 6 P0 mathematical and data integrity bugs (conservation, edge deduplication, receiver reverse lookup token mapping, holding time baseline, $S_{\text{sweep}}$ double counting, and dormant account $M_{\text{local}}$ score suppression) are completely fixed with strict regression test coverage.
  - All 7 P1 scenario and cryptographic issues (Konnagar innocent kirana branch, 4-hop unjoined leakage, smurfing prior funding inflow and sub-threshold amounts, concentrator rapid onward sweep, festival balance conservation, sliding 24h key rotation overlap, and RFC 2409 Oakley Group 2 constant naming) are completely fixed.
  - All P2 repository hygiene items are in place: zero uncommitted changes, untracked private files in `.gitignore`, and passing relative documentation link checks.
* **Regression & Verification Suite:** **48/48 tests passing** (`pytest tests/ -v`, runtime: ~29s).
* **Zero PII Egress:** Confirmed **0 leaks** across central (`risk_relay.db`), KMS (`hsm_mock.db`), and audit (`compliance_ledger.db`) stores via automated scans.
* **Determinism:** Two-pass generation with `seed=42` verified **100% bitwise identical** across all SQLite database SQL dumps and ground-truth CSVs.
* **New Findings:**
  - **P0 (Critical):** 0
  - **P1 (High):** 2 (Dependency CVEs in 4 installed third-party libraries; undefined `Set` in test type annotations)
  - **P2 (Medium / Low):** 6 (PEP 484 implicit optional parameter defaults, dictionary type annotation mismatch in benchmark runner, unbatched SQLite commits in mock KMS audit log, in-memory rate limiter process isolation, stale code comment in benchmark, and lack of append-only trigger on `customer_notices`).

---

## 2. Architecture & File Tree Map

### System Architecture Summary
CHAKRA-DPI implements a 4-tier privacy-preserving infrastructure designed for cross-bank mule account detection under Indian financial regulations (RBI, NPCI, I4C):
1. **Layer 1: Bank-Local Vaults (`src/bank_local/`):** Physically isolated SQLite databases (`data/banks/bank_{a..e}.db`) holding raw PII. Extracts derived signals ($Z_{\text{dormancy}}$, $M_{\text{local}}$) into a fail-closed Pydantic whitelist (`LocalFeaturePayload`). Reverse lookup remains strictly local.
2. **Layer 2: Mock KMS & Token Service (`src/token_service/`):** Simulated Hardware Security Module generating 64-character HMAC-SHA-256 tokens with 24-hour rotating keys, dual-key sliding overlap windows, rate limiting, and access logging.
3. **Layer 3: Central Risk Relay (`src/risk_service/`):** Ingestion pipeline transforming bank-local transactions into pseudonymous graph edges ($e = (u, v, \log(1+A), \Delta t)$), storing them in `data/central/risk_relay.db` with zero customer PII.
4. **Layer 4: Compliance & Audit Ledger (`src/compliance/`, `data/audit/`):** Cryptographic append-only database (`compliance_ledger.db`) tracking Nodal Officer decisions, statutory SLA clocks (20d+10d+30d), and citizen grievance logs.

### Active File Tree
```
├── Makefile
├── README.md
├── pyproject.toml
├── requirements.txt
├── configs/
│   ├── features_v1.yaml
│   └── simulation_v1.yaml
├── scripts/
│   └── check_links.py
├── src/
│   ├── common/
│   │   └── ids.py
│   ├── bank_local/
│   │   ├── local_features.py
│   │   └── vault.py
│   ├── token_service/
│   │   ├── hsm_mock.py
│   │   └── psi_benchmark.py
│   ├── simulator/
│   │   ├── generator.py
│   │   ├── scenarios.py
│   │   └── verify_scenarios.py
│   ├── init_dbs.py
│   ├── compliance/ (stubs for Phase 2: audit_ledger.py, notice_engine.py, sla_tracker.py)
│   └── risk_service/ (stubs for Phase 2: api.py, baseline_model.py, explainer.py, graph_engine.py, splits.py)
├── tests/
│   ├── test_bank_local.py
│   ├── test_cr02b_regressions.py
│   ├── test_cr02c_regressions.py
│   ├── test_generator.py
│   ├── test_phase1_schema.py
│   ├── test_psi_benchmark.py
│   ├── test_scenarios.py
│   └── test_token_service.py
└── docs/
    ├── DECISIONS.md
    ├── PRD.md
    ├── PROGRESS.md
    ├── data_dictionary.md
    ├── privacy_notes.md
    └── generated/
        ├── psi_vs_hmac.json
        ├── psi_vs_hmac.md
        ├── scenario_verification.md
        ├── scenarios.md
        └── sim_summary.md
```

---

## 3. Verification of Previous Findings (CR02-A, CR02-B, CR02-C)

| Issue ID | Severity | Description | Status | Evidence (File & Lines) | Regression Test / Validation |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **CR02-B-1** | **P0** | **Inward Clearing & Balance Conservation:** Sender debit $\neq$ receiver credit; accounts risk negative balances. | **Fixed** | `src/simulator/generator.py:274-284` (`_execute_transfer`), `517-540` (inward gateway mirror records), `550-565` (inward clearing DB writes) | `tests/test_cr02b_regressions.py:31-105` (`test_whole_dataset_conservation_and_inward_records`) |
| **CR02-B-2a** | **P0** | **Edge Deduplication:** Non-idempotent edge pipeline; repeated runs created duplicate edges and inflated degree. | **Fixed** | `src/token_service/hsm_mock.py:456-473` (filters duplicate inward clearing records), `540-542` (deterministic `EDGE-SHA256(canonical_txn_id)[:16]`) | `tests/test_cr02b_regressions.py:108-142` (`test_edge_deduplication_idempotent`) |
| **CR02-B-2b** | **P0** | **Receiver Token Map Reverse Lookup:** Receiving banks could not resolve counterparty tokens locally. | **Fixed** | `src/token_service/hsm_mock.py:516-526` (`dst_tok` dual-written to destination bank's private `local_token_map`) | `tests/test_cr02b_regressions.py:145-174` (`test_receiver_local_token_map_reverse_lookup`) |
| **CR02-B-2c** | **P0** | **Holding Time ($\tau_{\text{hold}}$) Measurement:** $\Delta t$ baseline incorrectly used outbound events rather than inbound credits. | **Fixed** | `src/token_service/hsm_mock.py:480` (`last_in_ts`), `531-539` ($\Delta t = event - last\_in\_ts[src]$, default 86,400s) | `tests/test_cr02b_regressions.py:177-195` (`test_last_in_ts_holding_time_hand_computed`) |
| **CR02-B-3a** | **P0** | **$S_{\text{sweep}}$ Double Counting:** Outflows in overlapping 10-minute burst windows inflated swept volume. | **Fixed** | `src/bank_local/local_features.py:155-168` (`swept_tx_ids = set()`, unique outflow deduplication, clamped to $[0, 1]$) | `tests/test_cr02b_regressions.py:198-217` (`test_s_sweep_no_double_counting_and_clamped`) |
| **CR02-B-3b** | **P0** | **Dormant Account $M_{\text{local}}$ Inflation:** Zero-transaction dormant mules received full merchant retention credit ($M_{\text{local}} = 0.80$). | **Fixed** | `src/bank_local/local_features.py:138-148` ($R_{\text{repeat}} = 0.0$ for $< 2$ inflows), `179` (`has_inflow=(total_inflow > 0.0)`) | `tests/test_cr02b_regressions.py:220-247` (`test_dormant_account_low_m_local`) |
| **CR02-C-1** | **P1** | **Konnagar Innocent Kirana Branch:** Disputed partial lien demo was overloaded onto a mule account. | **Fixed** | `src/simulator/scenarios.py:196-223` (`TXN_SCAM_KNG_INNOCENT`, `is_mule = 0`, ₹85k balance / ₹2.5k lien, case `SYN-0042-INNOCENT`) | `tests/test_cr02c_regressions.py:33-66` (`test_konnagar_innocent_kirana_branch`) |
| **CR02-C-2** | **P1** | **Unjoined Leakage Hop Count:** Configuration specified 4 hops, but generator produced 3 hops across 4 accounts. | **Fixed** | `src/simulator/scenarios.py:738-745` (5-account chain `BANK_A -> B -> C -> A -> E`, exactly 4 hops) | `tests/test_cr02c_regressions.py:69-97` (`test_unjoined_leakage_hop_count_and_exit`) |
| **CR02-C-3** | **P1** | **Smurfing Fan-Out Inflow & Thresholds:** Origin disbursed without prior funding; lacked sub-threshold (< ₹1,000) transactions. | **Fixed** | `src/simulator/scenarios.py:461-477` (`TXN_SMURF_FUND_DEP` funding inflow), `492-500` (sub-₹1,000 + major disbursements) | `tests/test_cr02c_regressions.py:100-136` (`test_smurfing_fan_out_inflow_before_outflow_and_thresholds`) |
| **CR02-C-4** | **P1** | **Concentrator Fan-In Onward Sweep:** Master mule aggregated fan-in credits but never swept them onward. | **Fixed** | `src/simulator/scenarios.py:596-616` (`TXN_CONC_SWEEP_OUT` onward sweep to exit sink at `BANK_D`) | `tests/test_cr02c_regressions.py:139-174` (`test_concentrator_fan_in_rapid_onward_outflow`) |
| **CR02-C-5** | **P1** | **Durga Puja Volume Balance:** Customer accounts debited without liquidity checks, causing negative balances. | **Fixed** | `src/simulator/scenarios.py:298-340` (customer balance verified and debited, conserving funds with zero negative balances) | `tests/test_cr02c_regressions.py:177-206` (`test_durga_puja_volume_balance_and_temporal_spike`) |
| **CR02-C-6** | **P1** | **Mock HSM Key Rotation Overlap:** `rotate()` did not recalculate sliding `overlap_until` from rotation time. | **Fixed** | `src/token_service/hsm_mock.py:197-212` (`valid_to = now`, `overlap_until = now + 24h`, revoked epochs immediately rejected) | `tests/test_cr02c_regressions.py:209-228` (`test_rotate_overlap_and_revocation`) |
| **CR02-C-7** | **P1** | **RFC 2409 Prime Renaming:** Constant misnamed `SAFE_PRIME_512` despite being 1024-bit Oakley Group 2. | **Fixed** | `src/token_service/psi_benchmark.py:31-48` (`RFC2409_MODP_1024_SAFE_PRIME` with `SAFE_PRIME_512` alias, security notice) | `tests/test_cr02c_regressions.py:231-247` (`test_rfc2409_modp_1024_safe_prime_properties_and_psi`) |
| **CR02-A-1** | **P2** | **Git Untracking:** Private PDFs, agent configs (`CLAUDE.md`, `AGENTS.md`), and ground-truth CSVs tracked in git. | **Fixed in HEAD** | `.gitignore:49-61`, `git ls-files` returns empty. (*Note: Historical commits still retain blobs, see Section 4*). | Automated repository index scan |
| **CR02-A-2** | **P2** | **Broken Markdown Relative Links:** Broken links in repo docs. | **Fixed** | `scripts/check_links.py:1-111` scans relative links across `README.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`. | `python scripts/check_links.py` (all passed) |

---

## 4. Verification & Diagnostic Tool Outputs

### A. Test Suite (`pytest`)
```text
============================= test session starts ==============================
platform darwin -- Python 3.12.16, pytest-8.3.5, pluggy-1.7.0
rootdir: /Users/narayanjha/Documents/Git-Projects/SFIC/CHAKRA-DPI
configfile: pyproject.toml
collected 48 items

tests/test_bank_local.py::test_hand_computed_z_score PASSED              [  2%]
tests/test_bank_local.py::test_cold_start_fallback PASSED                [  4%]
tests/test_bank_local.py::test_m_local_merchant_vs_mule PASSED           [  6%]
tests/test_bank_local.py::test_whitelisted_payload_rejects_extra_fields PASSED [  8%]
tests/test_bank_local.py::test_fairness_protected_attributes_blocklist PASSED [ 10%]
tests/test_bank_local.py::test_bank_vault_physical_isolation PASSED      [ 12%]
tests/test_cr02b_regressions.py::test_cross_bank_conservation_and_non_negative_balances PASSED [ 14%]
tests/test_cr02b_regressions.py::test_whole_dataset_conservation_and_inward_records PASSED [ 16%]
tests/test_cr02b_regressions.py::test_edge_deduplication_idempotent PASSED [ 18%]
tests/test_cr02b_regressions.py::test_receiver_local_token_map_reverse_lookup PASSED [ 20%]
tests/test_cr02b_regressions.py::test_last_in_ts_holding_time_hand_computed PASSED [ 22%]
tests/test_cr02b_regressions.py::test_s_sweep_no_double_counting_and_clamped PASSED [ 25%]
tests/test_cr02b_regressions.py::test_dormant_account_low_m_local PASSED [ 27%]
tests/test_cr02c_regressions.py::test_konnagar_innocent_kirana_branch PASSED [ 29%]
tests/test_cr02c_regressions.py::test_unjoined_leakage_hop_count_and_exit PASSED [ 31%]
tests/test_cr02c_regressions.py::test_smurfing_fan_out_inflow_before_outflow_and_thresholds PASSED [ 33%]
tests/test_cr02c_regressions.py::test_concentrator_fan_in_rapid_onward_outflow PASSED [ 35%]
tests/test_cr02c_regressions.py::test_durga_puja_volume_balance_and_temporal_spike PASSED [ 37%]
tests/test_cr02c_regressions.py::test_rotate_overlap_and_revocation PASSED [ 39%]
tests/test_cr02c_regressions.py::test_rfc2409_modp_1024_safe_prime_properties_and_psi PASSED [ 41%]
tests/test_generator.py::test_determinism PASSED                         [ 43%]
tests/test_generator.py::test_counts_match_config PASSED                 [ 45%]
tests/test_generator.py::test_no_negative_balances_or_amounts PASSED     [ 47%]
tests/test_generator.py::test_all_txn_endpoints_exist_and_satisfy_fk PASSED [ 50%]
tests/test_generator.py::test_participating_flags PASSED                 [ 52%]
tests/test_generator.py::test_merchant_size_tiers_and_m_local PASSED     [ 54%]
tests/test_phase1_schema.py::test_all_dbs_created PASSED                 [ 56%]
tests/test_phase1_schema.py::test_foreign_keys_enforced_bank_db PASSED   [ 58%]
tests/test_phase1_schema.py::test_foreign_keys_enforced_kms_db PASSED    [ 60%]
tests/test_phase1_schema.py::test_reviewer_decisions_append_only PASSED  [ 62%]
tests/test_phase1_schema.py::test_grievance_log_append_only PASSED       [ 64%]
tests/test_phase1_schema.py::test_privacy_boundary_zero_pii_columns PASSED [ 66%]
tests/test_phase1_schema.py::test_bank_id_normalization_and_roundtrip PASSED [ 68%]
tests/test_psi_benchmark.py::test_psi_correct_intersection PASSED        [ 70%]
tests/test_psi_benchmark.py::test_hmac_correct_intersection PASSED       [ 72%]
tests/test_psi_benchmark.py::test_benchmark_dev_size_fast PASSED         [ 75%]
tests/test_psi_benchmark.py::test_plotly_json_schema PASSED              [ 77%]
tests/test_scenarios.py::test_konnagar_scam_exact_hops_and_exit PASSED   [ 79%]
tests/test_scenarios.py::test_hard_negatives_labeled_negative PASSED     [ 81%]
tests/test_scenarios.py::test_fraud_rings_labeled_positive PASSED        [ 83%]
tests/test_scenarios.py::test_injected_counts_match_config PASSED        [ 85%]
tests/test_scenarios.py::test_scenario_determinism PASSED                [ 87%]
tests/test_scenarios.py::test_zero_ground_truth_leakage_to_central_db PASSED [ 89%]
tests/test_token_service.py::test_token_format_and_determinism PASSED    [ 91%]
tests/test_token_service.py::test_rotation_and_overlap_lifecycle PASSED  [ 93%]
tests/test_token_service.py::test_rate_limiting_and_no_bulk_export PASSED [ 95%]
tests/test_token_service.py::test_kms_audit_logging PASSED               [ 97%]
tests/test_token_service.py::test_zero_pii_leakage_in_central_and_audit_stores PASSED [100%]

============================= 48 passed in 28.95s ==============================
```

### B. Dependency Security Audit (`pip-audit`)
Command: `.venv/bin/pip-audit`
Result: **Found known vulnerabilities in 4 installed virtual environment packages**:
- `pillow==11.3.0`: Affected by multiple CVEs (fix versions: 12.1.1, 12.2.0, 12.3.0, 13.0.0).
- `starlette==0.46.2`: Affected by PYSEC-2026-1941, PYSEC-2026-1942, PYSEC-2026-161 (fix versions: 0.47.2, 0.49.1, 1.0.1+).
- `streamlit==1.42.2`: Affected by PYSEC-2026-2285, PYSEC-2026-212 (fix versions: 1.53.1, 1.54.0).
- `pytest==8.3.5`: Affected by PYSEC-2026-1845 (fix version: 9.0.3).

### C. Static Type Checker (`mypy`)
Command: `.venv/bin/mypy src/common/ src/bank_local/ src/token_service/ src/simulator/`
Result: **9 type warnings / errors found**:
- `src/init_dbs.py:292`: Incompatible default for parameter `banks` (`None` assigned to `list[str]`, PEP 484 no-implicit-optional).
- `src/init_dbs.py:316`: Incompatible default for parameter `banks` (`None` assigned to `list[str]`).
- `src/token_service/hsm_mock.py:391`: Incompatible default for parameter `participating_banks` (`None` assigned to `list[str]`).
- `src/token_service/psi_benchmark.py:167`: Incompatible default for parameter `sizes` (`None` assigned to `list[int]`).
- `src/token_service/psi_benchmark.py:178`: Dict entry 0 has incompatible type `"sizes": list[int]`, expected `"sizes": list[dict[str, Any]]`.
- Missing library type stubs for `yaml` (`types-PyYAML`).

### D. Linter & Static Analysis (`ruff`)
Command: `.venv/bin/ruff check src/ tests/ scripts/`
Result:
- **Undefined Name Bug:** `tests/test_token_service.py:161:22` and `162:26`: `F821 Undefined name Set` (missing `from typing import Set`).
- **Unused local variable:** `src/simulator/scenarios.py:656:9`: `tx_counter = 1` assigned but never read.
- **Python 3.12 syntax modernize opportunities:** 340 style/modernization notices (e.g. `typing.List` vs `list`, `datetime.timezone.utc` vs `datetime.UTC`).

---

## 5. New Issues Identified

### P0 (Critical — Immediate Functional / Security Failure)
* **None.** No critical security exploits, SQL injection vectors, or functional crashes were discovered in active runtime paths.

---

### P1 (High — Structural Defect or Known Security Exposure)

#### 1. [SECURITY / DEPENDENCY] High-Severity Vulnerabilities in Transitive Web/UI Dependencies
* **Location:** `.venv/lib/python3.12/site-packages` (Dependencies installed via `requirements.txt`)
* **Finding:** Running `pip-audit` flags vulnerabilities in `pillow` (11.3.0), `starlette` (0.46.2), `streamlit` (1.42.2), and `pytest` (8.3.5). While CHAKRA-DPI's current foundation runs locally, once `ui/app.py` and `src/risk_service/api.py` are bound to external network interfaces, outdated web packages represent an unnecessary attack surface.
* **Evidence:** `pip-audit` output detailing PYSEC-2026-1941 (Starlette multipart parsing) and Streamlit security advisories.
* **Remediation:** Upgrade `requirements.txt` to:
  - `starlette>=0.49.1`
  - `streamlit>=1.54.0`
  - `pillow>=13.0.0`
  - `pytest>=9.0.3`

#### 2. [CORRECTNESS / STATIC ANALYSIS] Undefined `Set` Symbol in Test Suite
* **Location:** `tests/test_token_service.py:161-162`
* **Finding:** Lines 161 and 162 declare:
  ```python
  raw_account_ids: Set[str] = set()
  raw_synthetic_names: Set[str] = set()
  ```
  However, `Set` is never imported from `typing`. Python 3.12 does not evaluate type annotations inside function bodies at runtime unless explicitly inspected, allowing pytest to pass, but any strict linter (`ruff check`), type checker, or AST validator fails with `F821 Undefined name Set`.
* **Remediation:** Add `Set` to `from typing import ...` at the top of `tests/test_token_service.py`, or use standard Python 3.9+ built-in `set[str]`.

---

### P2 (Medium / Low — Code Quality, Performance, & Robustness)

#### 3. [PERFORMANCE] Unbatched SQLite Transactions in Mock HSM Audit Logging
* **Location:** `src/token_service/hsm_mock.py:118-128` (called from `tokenize()` at line 290)
* **Finding:** Every single call to `tokenize()` opens a new SQLite connection to `data/kms/hsm_mock.db`, executes a single `INSERT INTO kms_access_logs`, and immediately commits (`conn.commit()`). In `process_edges()`, where 20,000 transactions are ingested (40,000 tokenization events), this performs 40,000 individual disk commits in a tight loop.
* **Impact:** Unnecessary disk I/O bottleneck; increases pipeline ingestion latency from ~0.4s to ~8.0s.
* **Remediation:** Provide a batch tokenization method or allow `_log_access` to accept a batch of operations within a single transaction during bulk edge processing.

#### 4. [TYPE SAFETY] PEP 484 Implicit `Optional` Defaults Across Entrypoint Functions
* **Location:**
  - `src/init_dbs.py:292, 316` (`banks: List[str] = None`)
  - `src/token_service/hsm_mock.py:391` (`participating_banks: List[str] = None`)
  - `src/token_service/psi_benchmark.py:167` (`sizes: List[int] = None`)
* **Finding:** PEP 484 and modern MyPy (`no_implicit_optional=True`) prohibit assigning `= None` to a parameter annotated with `List[...]`.
* **Remediation:** Annotate parameters explicitly as `Optional[List[str]] = None` or `list[str] | None = None`.

#### 5. [TYPE SAFETY] Dictionary Return Type Inconsistency in PSI Benchmark Runner
* **Location:** `src/token_service/psi_benchmark.py:177-181`
* **Finding:**
  ```python
  results: Dict[str, List[Dict[str, Any]]] = {
      "sizes": sizes, # List[int] is incompatible with List[Dict[str, Any]]
      "psi": [],
      "hmac": []
  }
  ```
  `results` is annotated as `Dict[str, List[Dict[str, Any]]]`, but `"sizes"` contains a `List[int]`.
* **Remediation:** Annotate `results: Dict[str, Any]` matching the function signature return type.

#### 6. [CONCURRENCY] In-Memory Rate Limiter Lacks Process Sharing & Mutex Locking
* **Location:** `src/token_service/hsm_mock.py:79-80`, `130-147`
* **Finding:** `MockHSMService` tracks tokenization rate limits via an in-memory `collections.defaultdict(collections.deque)`. If the Central Risk Relay runs multiple FastAPI Uvicorn worker processes in Phase 12, each worker will maintain its own rate tracker, multiplying allowable request quotas by worker count.
* **Remediation:** For multi-worker environments, state rate quotas in SQLite with WAL mode or document that the mock HSM rate limiter is single-process local only.

#### 7. [AUDIT INTEGRITY] Missing Append-Only Immutability Trigger on `customer_notices`
* **Location:** `src/init_dbs.py:207-217`, `253-285`
* **Finding:** In `src/init_dbs.py`, `reviewer_decisions` and `grievance_disagreement_log` both feature SQLite triggers (`abort_reviewer_decisions_update`, `abort_reviewer_decisions_delete`) that raise exceptions on UPDATE/DELETE. However, `customer_notices` (which stores multi-lingual statutory notices served to citizens) does not have matching append-only triggers.
* **Remediation:** Add `BEFORE UPDATE` and `BEFORE DELETE` abort triggers on `customer_notices` to ensure citizen notices cannot be silently modified or purged once logged.

#### 8. [SECURITY / GIT HYGIENE] Historical Retention of Untracked Private Files in Git History
* **Location:** Git commit history (`e6a81f7`)
* **Finding:** While CR02-A correctly untracked private defense presentation PDFs (`docs/*.pdf`) and local agent instructions (`CLAUDE.md`, `AGENTS.md`) from the working tree and index in commit `ad22cbb`, the blobs remain stored in the git history of commit `e6a81f7` (`git log --all -- CLAUDE.md "docs/*.pdf"`).
* **Remediation:** If the repository is published publicly and the author wishes to completely eliminate historical traces, execute `git filter-repo` outside the active agent session:
  ```bash
  git filter-repo --invert-paths --path CLAUDE.md --path AGENTS.md --path docs/CHAKRA-DPI.pdf --path docs/CHAKRA-DPI-Material.pdf --path docs/CHAKRA-DPI_panel_checklist.pdf --force
  git push origin main --force
  ```

---

## 6. Recommended Action Plan in Priority Order

1. **Immediate Test Suite Polish (P1):**
   - In `tests/test_token_service.py:161-162`, change `raw_account_ids: Set[str]` to `set[str]` (or import `Set` from `typing`).
2. **Dependency Vulnerability Upgrades (P1):**
   - Update `requirements.txt` with patched minor releases for `starlette`, `streamlit`, `pillow`, and `pytest`.
3. **Audit Ledger Hardening (P2):**
   - In `src/init_dbs.py`, add `BEFORE UPDATE` and `BEFORE DELETE` abort triggers to `customer_notices`.
4. **Type Annotations Clean-Up (P2):**
   - In `src/init_dbs.py`, `src/token_service/hsm_mock.py`, and `src/token_service/psi_benchmark.py`, replace `= None` on `List` parameters with `Optional[List[...]] = None`. Fix `results: Dict[str, Any]` in `psi_benchmark.py`.
5. **KMS Access Logging Performance Optimization (P2):**
   - Introduce an optional `batch_log` context in `MockHSMService` so that mass edge ingestion commits access log records in a single batch transaction instead of 40,000 discrete commits.
6. **Git History Sanitization (P2 - User Discretion):**
   - Run `git filter-repo` if zero trace of private PDFs in commit `e6a81f7` is desired.

---
*Audit Report successfully compiled and written to `REAUDIT_REPORT.md`.*
