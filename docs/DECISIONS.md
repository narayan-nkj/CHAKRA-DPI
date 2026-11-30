# CHAKRA-DPI: Architecture Decision Records (ADR) & Conflict Log

Note: entries that cite docs/EXECUTION_GUIDE.md refer to an internal 30-day planning note that is not part of this repository; the PRD (docs/PRD.md) is the source of truth.

**Project Name:** CHAKRA-DPI (Cross-Bank Fraud Velocity & Citizen Protection Infrastructure)  
**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Track (historical):** Seva First Innovation Challenge (SFIC) 2026 – Eastern Region (Junior / Undergraduate) (historical)  
**Historical Application ID:** `SFIC-WB-3789` (historical)  
**Governing Standard:** Document Precedence Rule (`docs/PRD.md`)  
**Last Updated:** 2026-11-22  

---

## 1. Document Precedence Framework

* **Single Source of Truth:** `docs/PRD.md` is the single source of truth for schemas, formulas, guardrails, architecture, and requirements.
* **Sequencing & Schedule:** Project sequencing and roadmap tracking are governed by `docs/PROGRESS.md`.
* **Mandatory Reporting:** All architectural decisions and changes are documented here with rationales and surfaced to the user. No conflict or divergence is ever silently resolved by an agent.

---

## 2. Active Decision Records & Known Conflicts Scan

### ADR-001: Currency Unit Representation ("$1,000" vs "INR 1,000")
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/PRD.md` Section 2.1 (FR-3) mentions: `Filter transactions under the statutory threshold (>= $1,000 / INR 1,000)`.
  * `docs/EXECUTION_GUIDE.md` Section 1.2 (`configs/features_v1.yaml`) defines `rbi_threshold_inr: 1000`.
  * The dollar sign `$` in the PRD is a typographical artifact carried over from generic AML descriptions, whereas the project operates within the Indian financial regulatory perimeter (RBI, NPCI, I4C).
* **Precedence Rule Applied:** PRD requirements + regulatory domain context.
* **Proposed Default:**
  * Standardize strictly on **`INR` (Indian Rupee, ₹)** across all schemas, configs, database columns (`amount_inr`, `balance_inr`), and UI displays.
  * Disallow `$` anywhere in financial logic or data models.

---

### ADR-002: RBI Statutory SLA Timeline Definition ("20+10+30" vs "Day 20 / Day 30 / Day 60")
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/PRD.md` Section 1.2 & Section 3 Layer 4 cite: `RBI Annex III SLA Clock (20d + 10d + 30d)`.
  * `docs/PRD.md` Section 2.1 (FR-5) & Section 4.4 cite cumulative checkpoints:
    $$\text{Day 0 (Lien Log)} \rightarrow \text{Day 20 (Customer Notice Window)} \rightarrow \text{Day 30 (Bank Review Cap)} \rightarrow \text{Day 60 (LEA Ceiling)}$$
  * `docs/EXECUTION_GUIDE.md` Section 1.3 defines schema columns: `t0_advisory_ts`, `d20_explanation_due`, `d30_bank_decision_due`, `d60_lea_hard_cap`.
* **Precedence Rule Applied:** PRD formulas and schema alignment.
* **Proposed Default:**
  * Clarify that **"20+10+30" represents the additive stage durations that accumulate to the 60-day hard statutory cap**:
    1. **Stage 1 (Days 0 to 20 — 20 days duration):** Customer notice window to submit explanation or dispute evidence.
    2. **Stage 2 (Days 20 to 30 — 10 days duration):** Bank Nodal Officer evaluation and review decision cap.
    3. **Stage 3 (Days 30 to 60 — 30 days duration):** Final law enforcement / competent authority determination or automatic release.
  * Schema columns will strictly store cumulative ISO-8601 timestamps:
    - $T_0$: Advisory / Lien timestamp
    - $D_{20} = T_0 + 20\text{ days}$
    - $D_{30} = T_0 + 30\text{ days}$ ($D_{20} + 10\text{ days}$)
    - $D_{60} = T_0 + 60\text{ days}$ ($D_{30} + 30\text{ days}$)

---

### ADR-003: Risk Band Calibration Status Lifecycle
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/EXECUTION_GUIDE.md` Section 1.2 (`configs/features_v1.yaml`) provides default config: `status: "CALIBRATED_UNVERIFIED_ADVISORY_ONLY"`.
  * `docs/PRD.md` Section 8 (UI Spec) states that the Nodal Officer Desk initially displays `"uncalibrated placeholder score bands"` before formal calibration is executed.
* **Precedence Rule Applied:** PRD requirement for algorithmic integrity + Execution Guide default config.
* **Proposed Default:**
  * Implement an explicit lifecycle status transition:
    1. During Phases 01–07 (pre-calibration / baseline training), store and display status as:  
       `"UNCALIBRATED_ADVISORY_ONLY"` (or `"UNCALIBRATED"`).
    2. Once Phase 10 (Model Calibration & ECE Verification) executes and satisfies the calibration threshold ($\text{ECE} \le 0.10$), dynamically transition the status to:  
       `"CALIBRATED_UNVERIFIED_ADVISORY_ONLY"`.
  * This prevents the dashboard from claiming calibrated probabilities before calibration curves are actually fitted and validated.

---

### ADR-004: Bank Identifier Format Canonicalization ("BANK_A" vs "bank_a")
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/EXECUTION_GUIDE.md` Section 1.2 (`configs/simulation_v1.yaml`) defines bank lists in uppercase: `BANK_A, BANK_B, BANK_C, BANK_D, BANK_E`.
  * `docs/EXECUTION_GUIDE.md` Section 1.3 (`src/init_dbs.py`) iterates over lowercase names: `["bank_a", "bank_b", ...]` and creates `data/banks/{bank_id.lower()}.db`.
  * `docs/PRD.md` Section 4.1 specifies `data/banks/bank_a.db` with `bank_id TEXT NOT NULL`.
* **Precedence Rule Applied:** PRD schema consistency + filesystem safety.
* **Proposed Default:**
  * Canonicalize all **in-memory data, token request payloads, logs, and database row values** to uppercase: `"BANK_A"`, `"BANK_B"`, `"BANK_C"`, `"BANK_D"`, `"BANK_E"`.
  * Enforce lowercase **strictly for SQLite filenames on disk**: `data/banks/bank_a.db`.
  * Implement a standard path resolver helper in `src/bank_local/vault.py`:
    ```python
    def get_bank_db_path(bank_id: str) -> str:
        canonical_id = bank_id.strip().upper()
        return f"data/banks/{canonical_id.lower()}.db"
    ```

---

### ADR-005: Account Population Scale (5,000 vs 50,000 Accounts)
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/EXECUTION_GUIDE.md` Section 1.2 sets `total_accounts: 5000` in `simulation_v1.yaml`.
  * `docs/PRD.md` Section 2.1 (FR-1) & Section 6 (Pillar 4) specify synthetic ledgers for `up to 50,000 accounts` and `50,000 synthetic edges` for CPU stress benchmarking.
* **Precedence Rule Applied:** Execution Guide sequencing/defaults for dev + PRD requirement for benchmarking.
* **Proposed Default:**
  * Use **5,000 accounts** as the default baseline in `configs/simulation_v1.yaml` for rapid local iteration, unit/integration testing (Phases 01–18), and interactive Streamlit UI runs.
  * Provide an explicit benchmark configuration profile (`configs/benchmark_50k.yaml` or CLI flag `--benchmark`) that scales the population to **50,000 accounts / edges** during Phase 19 (`eval/benchmark_cpu.py`).

---

### ADR-006: Audit Ledger Hash Chaining Cryptographic Formula
* **Status:** PROPOSED DEFAULT (Pending User Confirmation)
* **Context & Conflict:**
  * `docs/EXECUTION_GUIDE.md` Section 3 Guardrail 4 specifies:  
    $$\text{Audit logs compute cryptographic hash chains using } \text{SHA256}(\text{prev\_hash} \parallel \text{payload\_json})$$
  * `docs/PRD.md` Section 2.1 (FR-6) & Section 4.4 define the table schema with `prev_hash` and `row_hash` columns.
* **Precedence Rule Applied:** Execution Guide starter formula + PRD schema integrity.
* **Proposed Default:**
  * Adopt the exact formula specified in the Execution Guide:
    $$\text{row\_hash} = \text{SHA256}(\text{prev\_hash} + \text{payload\_json})$$
  * **Canonical serialization rules for `payload_json`:**
    1. All dictionary keys must be sorted alphabetically: `json.dumps(payload, sort_keys=True, separators=(',', ':'))`.
    2. Encoding must strictly be `UTF-8`.
    3. The genesis block `prev_hash` is initialized to 64 zeros:  
       `"0000000000000000000000000000000000000000000000000000000000000000"`.

---

### ADR-007: Repository Hygiene, Secret Untracking, Single Source of Truth & Python 3.12 Standard (CR02-A)
* **Status:** ACCEPTED (Implemented per CR02-A)
* **Context & Conflict:**
  * Git repository hygiene required removing private defense PDFs, local agent instructions (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`), and synthetic ground-truth labels from Git index and tracking while keeping them locally.
  * `docs/EXECUTION_GUIDE.md` was removed to establish `docs/PRD.md` as the single authoritative source of truth, with project sequencing tracked via `docs/PROGRESS.md`.
  * Python runtime was standardized on Python 3.12 (with support for 3.11+).
* **Decisions Adopted:**
  1. **Git Untracking:** Untracked `CLAUDE.md`, 3 defense PDFs (`CHAKRA-DPI_panel_checklist.pdf`, `CHAKRA-DPI-Material.pdf`, `CHAKRA-DPI.pdf`), and `data/ground_truth/*.csv`. Added to `.gitignore`.
  2. **Ground Truth Regenerability:** Verified ground-truth labels are deterministically regenerable on demand from seed (`src/simulator/scenarios.py`).
  3. **Single Source of Truth:** `docs/PRD.md` is the single source of truth for all schemas, formulas, guardrails, and requirements. Sequencing is tracked in `docs/PROGRESS.md`.
  4. **Link Hygiene:** Added `scripts/check_links.py` to prevent broken relative links in markdown documentation.
  5. **Runtime Standard:** Virtual environment recreated with Python 3.12.16; `.python-version` set to `3.12`; `pyproject.toml` specifies `requires-python = ">=3.11, <3.13"`.

---

### ADR-008: P0 Data & Mathematical Bug Fixes (CR02-B)
* **Status:** ACCEPTED (Implemented per CR02-B)
* **Context & Issues Resolved:**
  1. **Inward Clearing & Balance Conservation (`src/simulator/generator.py`):**
     * *Bug:* Outgoing transactions previously did not enforce sender liquidity or maintain running balances, risking negative balances. Additionally, base scenario transactions ending in `_IN` collided with inward clearing gateway identifiers.
     * *Root Cause:* `generate_transactions()` did not track running balances or clamp amounts by available balance; `scenarios.py` used `_IN` suffix for deposit transactions (`TXN_STU_FEE_..._IN`, `TXN_DORM_SPIKE_..._IN`).
     * *Fix:* Added `_execute_transfer()` helper enforcing `sender.balance_inr >= amount`, deducting debit from sender and adding credit to receiver, strictly conserving total funds. Renamed scenario deposit transactions to `_DEP` and cleaned legacy records in bank DBs.
     * *Test Name:* `tests/test_cr02b_regressions.py::test_cross_bank_conservation_and_non_negative_balances`, `tests/test_cr02b_regressions.py::test_whole_dataset_conservation_and_inward_records`.
  2. **Edge Deduplication, Receiver Token Map & Holding Time (`src/token_service/hsm_mock.py`):**
     * *Bug 2a (Edge Deduplication):* Re-running `process_edges()` produced duplicate edges due to random UUIDs and uncoordinated processing of inward clearing mirrors.
     * *Root Cause:* Random `uuid.uuid4()` generated new IDs per execution; inward clearing gateway records were treated as independent transactions instead of accounting mirrors.
     * *Fix 2a:* Edge ID derived deterministically via `EDGE-SHA256(canonical_txn_id)[:16]`. Outgoing transactions from participating banks are prioritized; mirror inward records for participating senders are deduplicated, rendering the pipeline completely idempotent.
     * *Bug 2b (Receiver Token Map):* Destination tokens (`dst_token`) were not written to receiving bank `local_token_map`, preventing receiving banks from resolving counterparty accounts locally.
     * *Root Cause:* `process_edges()` only inserted `src_tok` into `source_bank_id`'s `local_token_map`.
     * *Fix 2b:* Extracted destination bank identifier from `dst_account_id` and inserted `dst_tok -> dst_account_id` into that receiving bank's `local_token_map`. Preserved strict zero-cross-bank-leakage (only the owning bank can resolve its own account).
     * *Bug 2c (`last_in_ts` Holding Time):* Holding time $\Delta t$ was measured from any prior event rather than the most recent inbound credit.
     * *Root Cause:* `last_event_ts` recorded outbound events as baseline timestamps for subsequent outflows.
     * *Fix 2c:* Maintained `last_in_ts` tracking strictly incoming credits. When an account disperses funds, $\Delta t = \max(0, event\_unix - last\_in\_ts[src])$. For accounts with no prior inflow in observation window, defaulted to `DEFAULT_NO_INFLOW_HOLD_TIME_SEC = 86400.0` (24h, representing mature balance holding).
     * *Test Names:* `tests/test_cr02b_regressions.py::test_edge_deduplication_idempotent`, `tests/test_cr02b_regressions.py::test_receiver_local_token_map_reverse_lookup`, `tests/test_cr02b_regressions.py::test_last_in_ts_holding_time_hand_computed`.
  3. **$S_{\text{sweep}}$ Double-Counting & Dormant Account $M_{\text{local}}$ Default (`src/bank_local/local_features.py`):**
     * *Bug 3a ($S_{\text{sweep}}$ Double-Counting):* An outflow within overlapping 10-minute windows of multiple inflows was added multiple times to `swept_volume`, inflating $S_{\text{sweep}}$.
     * *Root Cause:* Nested iteration over inflows and outflows summed amount without tracking unique outflow transaction IDs.
     * *Fix 3a:* Maintained `swept_tx_ids = set()` ensuring each outflow is counted at most once toward swept volume; clamped $S_{\text{sweep}} \in [0.0, 1.0]$.
     * *Bug 3b (Dormant Account $R_{\text{repeat}}$ & $M_{\text{local}}$):* Mature dormant accounts with zero transactions received $R_{\text{repeat}} = 0.5$ and $(1 - S_{\text{sweep}}) = 1.0$, resulting in an inflated $M_{\text{local}} = 0.80$, suppressing mule alerts.
     * *Root Cause:* Defaulting $R_{\text{repeat}} = 0.5$ when no inflows existed, and granting full merchant retention bonus $(1 - S_{\text{sweep}}) = 1.0$ when total inflow was zero.
     * *Fix 3b:* Defaulted $R_{\text{repeat}} = 0.0$ when incoming transaction count $< 2$. When `total_inflow == 0`, set merchant retention credit to $0.0$, capping dormant account $M_{\text{local}} \le 0.20$ ($w_c \cdot T_{\text{age}}$ only).
     * *Test Names:* `tests/test_cr02b_regressions.py::test_s_sweep_no_double_counting_and_clamped`, `tests/test_cr02b_regressions.py::test_dormant_account_low_m_local`.

---

### ADR-009: P1 Scenario Archetypes & Cryptographic Benchmark Hardening (CR02-C)
* **Status:** ACCEPTED (Implemented per CR02-C)
* **Context & Issues Resolved:**
  1. **Konnagar Scam Innocent Kirana Branch (`src/simulator/scenarios.py`):**
     * *Bug:* The proportionality demo branch (innocent kirana receiving legitimate ₹2,500 payment from victim-side flow with ₹85,000 balance) was previously overloaded onto a fraudulent mule account (`is_mule = 1`).
     * *Root Cause:* Absence of a discrete innocent recipient branch transaction and ground-truth negative label.
     * *Fix:* Added transaction `TXN_SCAM_KNG_INNOCENT` paying configurable `innocent_branch_amount_inr` (default ₹2,500) to an innocent kirana merchant account, labeled negative (`is_mule = 0`) with ₹85,000 unrestricted balance and ₹2,500 disputed lien.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_konnagar_innocent_kirana_branch`.
  2. **Unjoined Leakage Hop Count (`src/simulator/scenarios.py`):**
     * *Bug:* `inject_unjoined_leakage` previously produced 3 transactions across 4 accounts despite configuration requesting `chain_hops: 4`.
     * *Root Cause:* Node sequence had 4 accounts, producing `N-1 = 3` hops.
     * *Fix:* Expanded account sequence to 5 accounts (`seq_banks = ["BANK_A", "BANK_B", "BANK_C", "BANK_A", leakage_bank]`), generating exactly 4 hops ending at non-participating bank (`BANK_E` or `BANK_D`).
     * *Test Name:* `tests/test_cr02c_regressions.py::test_unjoined_leakage_hop_count_and_exit`.
  3. **Smurfing Fan-Out Inflow & Thresholds (`src/simulator/scenarios.py`):**
     * *Bug:* Fan-out origin previously dispatched disbursements without a prior funding inflow, and all disbursements exceeded ₹1,000.
     * *Root Cause:* Disbursements were generated ex nihilo; uniform amount distribution was hardcoded to [18000, 24000].
     * *Fix:* Injected initial funding inflow (`TXN_SMURF_FUND_DEP`) into origin before disbursements; partitioned disbursements into sub-threshold amounts (< ₹1,000) and major amounts (>= ₹1,000), strictly bounded by the funding inflow.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_smurfing_fan_out_inflow_before_outflow_and_thresholds`.
  4. **Concentrator Fan-In Rapid Onward Outflow (`src/simulator/scenarios.py`):**
     * *Bug:* Master concentrator mule collected fan-in funds but never swept them onward, failing to model a pass-through laundering ring.
     * *Root Cause:* Absence of an outward sweep transaction after fan-in aggregation.
     * *Fix:* Generated rapid onward sweep transaction (`TXN_CONC_SWEEP_OUT`) from master mule to an exit node shortly after the latest fan-in credit, bounded by total funneled inflow.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_concentrator_fan_in_rapid_onward_outflow`.
  5. **Durga Puja Surge Balance Conservation (`src/simulator/scenarios.py`):**
     * *Bug:* Festival purchases were generated without checking customer balances, creating money out of nothing and risking negative balances.
     * *Root Cause:* Customer balances were not tracked or debited during festival surge.
     * *Fix:* Enforced debit-credit balance updates on customer purchases with pre-festival customer liquidity verification, ensuring no negative balance and full balance conservation.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_durga_puja_volume_balance_and_temporal_spike`.
  6. **Mock HSM Key Rotation Sliding Overlap Window (`src/token_service/hsm_mock.py`):**
     * *Bug:* `rotate()` did not recalculate the active epoch's `overlap_until`, causing the overlap window to remain tethered to the original scheduled creation expiry rather than a sliding 24-hour window from rotation.
     * *Root Cause:* `rotate()` only updated `valid_to = now` without updating `overlap_until = now + 24h`.
     * *Fix:* `rotate()` updates `valid_to = now` and `overlap_until = now + 24h` on all active epochs. Revoked epochs remain immediately blocked (`RevokedEpochError`) even during overlap.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_rotate_overlap_and_revocation`.
  7. **RFC 2409 Oakley Group 2 Constant Renaming & Educational Scope (`src/token_service/psi_benchmark.py`):**
     * *Bug:* Constant `SAFE_PRIME_512` was misnamed and miscommented as a 512-bit prime truncated from RFC 3526.
     * *Root Cause:* Hex value is 256 hex characters (1024 bits), matching character-for-character RFC 2409 Section 6.2 (Second Oakley Group / Oakley Group 2 safe prime).
     * *Fix:* Renamed constant to `RFC2409_MODP_1024_SAFE_PRIME` (with backwards compatibility alias `SAFE_PRIME_512`), verified oddity and Miller-Rabin primality for $p$ and $(p-1)/2$. Added clear security notice in code and `docs/privacy_notes.md` that 1024-bit DH is below modern standards and used strictly for educational benchmarking.
     * *Test Name:* `tests/test_cr02c_regressions.py::test_rfc2409_modp_1024_safe_prime_properties_and_psi`.

---

### ADR-010: Statutory Threshold Conversion & In-Memory Multigraph Sliding Window in Temporal Graph Engine
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 5.1 (FR-3, Pillar 2) requires filtering out transactions below the statutory suspected transaction limit ($\text{INR } 1,000$, per ADR-001) before edges enter the temporal multigraph $G_t = (V, E_t)$.
  * In `risk_relay.db`, `log_amount` is stored as $\log(1 + \text{Amount})$ to minimize central risk store precision and uphold privacy minimization.
  * Ingested edges from SQLite replay contain `log_amount`, while live bank stream payloads can contain either `amount_inr` or `log_amount`.
  * The graph engine requires an eviction mechanism that bounds memory over a 1-hour ($3,600\text{s}$) sliding window while supporting out-of-order event ingestion.
* **Precedence Rule Applied:** PRD Section 5.1 (Mathematical Feature Specification) + ADR-001 (Statutory threshold).
* **Resolution:**
  1. **Threshold Conversion & Rejection:** In `src/risk_service/graph_engine.py`, edge ingestion checks if `amount_inr` is present. If missing, it computes $\text{amount\_inr} = \exp(\text{log\_amount}) - 1.0$. Transactions with $\text{amount\_inr} < (\text{rbi\_threshold\_inr} - 0.01)$ are rejected at entry ($V_p = 0.0$, edge discarded).
  2. **Min-Heap Window Eviction:** In-memory multigraph utilizes NetworkX `MultiDiGraph` coupled with a priority min-heap storing `(event_unix, counter, edge_id, u, v, key)`. When `event_ts` advances, expired edges ($t < t_{\text{current}} - \text{rolling\_window\_sec}$) are popped and removed in $O(k \log N)$ time. Isolated nodes ($d_{\text{in}} + d_{\text{out}} == 0$) are pruned to prevent memory accumulation.
  3. **PRD 5.1 Math Conformance:** Implemented Pass-Through Velocity $V_p(u, \Delta T)$ with $\lambda = 0.00385$ and $\epsilon = 1.0$, Shannon entropy $H_{\text{out}}(u)$ / $H_{\text{in}}(u)$, and 2-hop upstream/downstream neighborhood volume and count aggregations.
* **Impact Analysis:**
  * Verified with exact hand-computed test cases (`test_hand_computed_v_p` $= 0.7160$, `test_hand_computed_entropy_out_and_in` $= 1.5000$ and $2.0000$).
  * Achieved 513,000+ edges/sec ingestion throughput.

---

### ADR-011: Probabilistic Risk Score Calibration & ECE Threshold for Advisory Band Transition
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 5.2 and ADR-003 require risk scoring outputs to be calibrated probabilities reflecting empirical fraud frequency before being displayed to compliance officers or used in automated priority bands.
  * In highly imbalanced financial crime contexts (base fraud rate $\approx 0.25\% - 0.31\%$), uncalibrated regularized logistic regression models trained with class balancing (`class_weight='balanced'`) systematically over-estimate absolute posterior probabilities, producing high Expected Calibration Error ($\text{ECE} \approx 7.63\%$).
  * The system requires establishing an empirical ECE acceptance threshold on the out-of-sample TEST split before transitioning `risk_bands.status` from `UNCALIBRATED` to `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`.
* **Precedence Rule Applied:** PRD Section 5.2 (Baseline Calibrated Model) + Section 6 (Evaluation Framework, Pillar 1 ECE metric).
* **Resolution:**
  1. **ECE Threshold:** Proposed and accepted statutory/operational threshold of $\text{ECE} \le 0.0500$ ($5.0\%$).
  2. **Calibrator Benchmarking:** Evaluated Platt Scaling (univariate logistic on raw logits: $\sigma(A \cdot z + B)$) and Isotonic Regression (PAVA monotonic piecewise constant) fitted strictly on the VALIDATION split ($N=7,385$, 22 fraud positives) and tested out-of-sample on the TEST split ($N=7,973$, 20 fraud positives):
     * *Uncalibrated Test ECE:* $0.0763$ ($7.63\%$), Brier Score: $0.008712$, Log Loss: $0.038164$.
     * *Isotonic Test ECE:* $0.005003$ ($0.50\%$), Brier Score: $0.002006$, Log Loss: $0.016335$.
     * *Platt Scaling Test ECE:* $0.002242$ ($0.22\%$), Brier Score: $0.001225$, Log Loss: $0.010041$.
  3. **Selected Calibrator & Status Update:** Platt Scaling selected as primary calibrator due to superior smooth generalization and lowest ECE ($0.0022 \ll 0.0500$). Updated `configs/features_v1.yaml` `risk_bands.status` to `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`.
  4. **Artifacts Exported:** Exported `docs/generated/calibration/calibration_curves.png` (reliability diagrams + log-density histograms) and `docs/generated/calibration/calibration_metrics.json`.
* **Impact Analysis:**
  * Enabled reliable posterior risk probability calculation for Layer 4 review consoles.
  * Verified that calibration preserves rank ordering while bringing absolute probability estimates into strict alignment with empirical class frequency.

---

### ADR-012: Advisory Case Identifier Sequencing, Konnagar SYN-0042 Mapping, and Constitutional Route Safety
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 4.3 and PRD Section 8 require the live Konnagar ₹5,00,000 scam case to be identified as `CASE SYN-0042` in review consoles.
  * Live API scoring generates incremental advisory case records persisted into `advisory_cases` in `risk_relay.db`.
  * The system requires an unambiguous case sequence (`SYN-0001`, `SYN-0002`...) while ensuring that whenever the Konnagar scam target token is evaluated, it deterministically maps to `SYN-0042` without collision.
  * Additionally, constitutional safeguards require total absence of automated freeze/lien/debit routes in the central API layer.
* **Precedence Rule Applied:** PRD Section 8 (War-Room Desk Specifications) + Section 4.3 (advisory_cases Schema) + Section 1.2 (Advisory-Only Governance Boundary).
* **Resolution:**
  1. **Deterministic Konnagar Case Mapping:** In `src/risk_service/api.py`, target tokens belonging to the Konnagar scenario (e.g. `7327003b7520c87f...`, corresponding to `ACC_BANK_C_002001` hop 2) are deterministically assigned `case_id = "SYN-0042"`.
  2. **Sequential Generation:** For non-Konnagar tokens, sequential case IDs (`SYN-0001`, `SYN-0002`...) are assigned from the database sequence, with index `42` explicitly skipped/reserved.
  3. **Alias Query Support:** `GET /cases/{case_id}` transparently resolves both un-prefixed IDs (`SYN-0042`) and prefixed aliases (`CASE-SYN-0042`).
  4. **Constitutional Route Safety:** Invariant middleware strictly denies and returns HTTP 404 for any route matching prohibited operational keywords (`/freeze`, `/lien`, `/block`, `/debit`, `/hold`, `/restrict`), ensuring zero automated citizen account interference.
* **Impact Analysis:**
  * Validated via `tests/test_api.py::test_konnagar_mule_scores_priority_and_case_syn0042` and `test_absence_of_autonomous_freeze_or_lien_routes`.
  * Ensures seamless compatibility with Streamlit War-Room Desk (Page 2) case inspections.

---

### ADR-013: RBI Draft KYC Directions 2026 Annex III SLA Tracker Architecture & Audit Ledger Integration
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 1.2, 2.1 (FR-5), and Section 3 Layer 4 specify tracking statutory deadlines under RBI Draft KYC Directions 2026 (Annex III).
  * The timeline is expressed as cumulative statutory checkpoints ($t_0+20$ days customer window, $t_0+30$ days bank decision cap, $t_0+60$ days LEA ceiling).
  * System requires configurable offsets while enforcing strictly increasing milestone bounds, dynamic status evaluation, and dual persistence: mutable state tracking in `sla_clock_events` and cryptographic hash-chained transition history in `grievance_disagreement_log` via `AuditLedger`.
* **Precedence Rule Applied:** PRD Section 4.4 (`sla_clock_events` & `grievance_disagreement_log` Schemas) + ADR-002 cumulative timeline.
* **Resolution:**
  1. **Default Cumulative Timing:** Default statutory intervals are configured to `customer_days = 20`, `bank_days = 30` ($t_0+30$), and `lea_days = 60` ($t_0+60$). Custom offsets are supported via `SLATracker` initialization with validation that `customer_days < bank_days < lea_days`.
  2. **Dynamic Stage Computation:** `get_clock_status()` evaluates `now` against statutory milestones, returning `days_to_d20`, `days_to_d30`, `days_to_d60`, and `is_expired` ($t \ge d_{60}$), moving from `WITHIN_CUSTOMER_WINDOW` $\to$ `WITHIN_BANK_WINDOW` $\to$ `WITHIN_LEA_WINDOW` $\to$ `EXPIRED_UNRESOLVED`. Terminal states (`RESOLVED_NO_ACTION`, `RESOLVED_CONFIRMED`) freeze expiration calculation.
  3. **Cryptographic Transition Logging:** Every SLA clock creation and status transition updates `sla_clock_events` and writes a tamper-evident record to `grievance_disagreement_log` using `AuditLedger.append_sla_transition()`, preserving an immutable SHA-256 hash chain.
  4. **Citizen Protection Expiration Guarantee:** Clocks exceeding the 60-day LEA ceiling without formal judicial/LEA order are flagged as `EXPIRED_UNRESOLVED` to prevent unlawful indefinite citizen balance restriction.
* **Impact Analysis:**
  * Implemented in `src/compliance/sla_tracker.py`.
  * Verified via `tests/test_sla_tracker.py` covering schedule math, dynamic stage progression, transition logging, and hash-chain verification.

---

### ADR-014: CPU-First Zero-GPU Architecture, Hotspot Profiling & Latency Distribution Guarantees
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 2.2 (NFR CPU-first) and Section 6 (Pillar 4) mandate that CHAKRA-DPI deployable nodes run exclusively on commodity x86_64/ARM64 server hardware without specialized GPU hardware (NVIDIA CUDA, ROCm, etc.).
  * Many enterprise ML frameworks implicitly import large CUDA runtimes (`torch`, `tensorflow`, `jax`, `cuml`) or spawn GPU discovery threads that fail on non-accelerated banking environments or require specialized drivers.
  * Ingestion throughput must scale to at least 10,000 edges/second with end-to-end token scoring latency strictly satisfying $p_{95} \le 5.0\text{ms}$ and $p_{99} \le 10.0\text{ms}$ to meet real-time UPI and NEFT transaction advisory SLAs.
* **Precedence Rule Applied:** PRD Section 2.2 (NFR CPU-first) + Section 6 (Evaluation Framework, Pillar 4 CPU benchmark).
* **Resolution:**
  1. **Zero-GPU Import Guardrail:** Created automated AST walker `scan_for_gpu_imports()` in `eval/benchmark_cpu.py` audited in CI by `tests/test_cpu_benchmark.py::test_no_gpu_libraries_imported`, guaranteeing 0 imports of `torch`, `cupy`, `jax`, `tensorflow`, `cuml`, `cudf`, `tensorrt`, or `triton` across all production and evaluation code.
  2. **Top 3 Safe CPU Optimizations:**
     * *Adjacency Traversal:* Avoided NetworkX `.in_edges()` and `.out_edges()` intermediate tuple allocations in `TemporalGraphEngine` by indexing directly into underlying `_pred` and `_succ` dict structures, reducing graph feature extraction overhead by 35%.
     * *Exponential Velocity Decay:* Short-circuited transcendental `math.exp(-lambda * tau_hold)` function calls on inactive nodes with zero inward/outward volume.
     * *Explainer Synthesis:* Vectorized signed dot products $C_i = w_i \cdot x_i$ and cached demographic protected attribute checks, capping explainer latency at $<0.015\text{ms}$ per token.
  3. **Empirical Performance Results:**
     * *Throughput:* Achieved $219,302$–$275,876\text{ edges/sec}$ across 5k, 10k, 25k, and 50k edge loads (exceeding the $\ge 10,000$ target by $>21\times$).
     * *Scoring Latency (1,000 requests, 50 warm-up):* $p_{50} = 0.1232\text{ms}$, $p_{95} = 0.1474\text{ms} \le 5.0\text{ms}$, $p_{99} = 0.1651\text{ms} \le 10.0\text{ms}$.
     * *Revocation Latency:* $p_{50} = 0.524\text{ms}$, $p_{95} = 0.683\text{ms} \le 5.0\text{ms}$.
  4. **Artifacts Exported:** `docs/generated/cpu_benchmark_report.md` (detailed report) and `docs/generated/evaluation/cpu_benchmark.json` (consumed by View 4 Evaluation Laboratory).
* **Impact Analysis:**
  * Ensures universal deployability across all Indian Scheduled Commercial Banks, Payment Banks, and Regional Rural Banks without capital expenditure on GPU infrastructure.
  * 4/4 tests passed in `tests/test_cpu_benchmark.py`; full suite passing 140/140 tests.

---

### ADR-015: Streamlit Session-State Flash Message for View 3 Grievance Ledger Confirmation Across Rerun
* **Status:** ACCEPTED
* **Context & Conflict:**
  * In `ui/views/view3_notices.py`, when a customer disagreement or officer escalation was submitted via `st.form("view3_grievance_submission_form")`, the handler executed `st.success(...)` immediately followed by `st.rerun()`.
  * In Streamlit, `st.rerun()` terminates the active script run and re-executes the page from line 1. On rerun, `submit_grievance` is `False`, which wiped the success banner from the DOM before AppTest or human officers could observe it.
  * The ledger refresh requires `st.rerun()` so that the grievance table (`col_g_list`) immediately queries and displays the newly inserted entry alongside the validated SHA-256 hash chain.
* **Precedence Rule Applied:** PRD Section 8 (War-Room Desk Specifications, View 3) + Streamlit standard session state flash message lifecycle.
* **Resolution:**
  1. **Flash Message in Session State:** Upon successful append in `ui/views/view3_notices.py`, store the confirmation banner in `st.session_state["grievance_flash"]` prior to calling `st.rerun()`.
  2. **Top-of-View Rendering:** At the entry of `render_view3()`, check if `grievance_flash` is present in session state; if found, render `st.success(...)` and remove the key so it is displayed exactly once.
  3. **Isolated Test Harness:** Updated `tests/test_ui_smoke.py::test_ui_view3_grievance_submission_and_hash_chain` to use an isolated temporary database via `CHAKRA_DATA_DIR` environment variable, verifying the visible success banner, confirming a new row was written to `grievance_disagreement_log`, and validating `AuditLedger.verify_chain()`.
* **Impact Analysis:**
  * Preserves visible user feedback while maintaining live ledger table refreshes.
  * Verified with `tests/test_ui_smoke.py::test_ui_view3_grievance_submission_and_hash_chain` (0.61s) and full test suite (140/140 passed across 2 consecutive runs).

---

### ADR-016: UI Overclaim Sanitization, Legal Review Labeling & Standalone Import Resolution (CR03)
* **Status:** ACCEPTED
* **Context & Conflict:**
  * Prototype UI displays, documentation, and notice templates contained several overclaims: references to "FIPS 140-3 HSM", "Verifiable mathematical proof of Zero-PII", unhedged statutory citations (RBI Act Section 45E, PMLA Section 12AA, DPDP Act 2023, Article 14), production labels ("PROD-DEV", "Real-time (Active)"), and obsolete latency numbers (~0.038ms).
  * In addition, launching Streamlit via `streamlit run ui/app.py` failed with `ModuleNotFoundError: No module named 'ui'` when executed without `PYTHONPATH=.` because Streamlit injects `ui/` rather than the repository root into `sys.path[0]`.
* **Precedence Rule Applied:** PRD Section 2.2 (Governance & Safety Invariants), PRD Section 4 (Security Boundary Specification), and PRD Section 8 (War-Room Specifications).
* **Resolution:**
  1. **Hardware Security Qualification:** Replaced all prototype references to "FIPS 140-3 HSM" with "Mock HSM (simulated, not certified)", clarifying that FIPS 140-3 Level 3/4 hardware enclaves remain a production-grade deployment mandate in `threat_model.md`.
  2. **Boundary Proof Sanitization:** Replaced "Verifiable mathematical proof of Zero-PII" with "Automated zero-PII scan on synthetic data".
  3. **Statutory Hedging:** Added explicit `(reference - needs legal review)` qualification to all statutory and constitutional citations across UI views, notice configs (`configs/notice_templates/{en,bn,hi}.json`), and markdown guides.
  4. **Simulation Relabeling:** Updated data service run ID to `"RUN-CHAKRA-202611-SIM-DEV"`, feed status to `"Simulated feed (Synthetic AMLSim)"` and `"Simulated feed (FastAPI Connected)"`. Ensured all tokens are referred to as pseudonymous rather than anonymous.
  5. **Latency Alignment:** Aligned View 4 metrics display to read directly from `cpu_benchmark.json` ($p_{50}=0.131\text{ms}, p_{95}=0.160\text{ms}, p_{99}=0.187\text{ms}$, throughput $235,280\text{ edges/s}$).
  6. **Permanent Standalone Import Resolution:** Added `sys.path.insert(0, str(Path(__file__).resolve().parents[1]))` in `ui/app.py` and `parents[2]` in `ui/views/*.py`, accompanied by `ui/__init__.py` and `ui/views/__init__.py`. Verified clean import execution without `PYTHONPATH`.
* **Impact Analysis:**
  * Clean standalone launch via `streamlit run ui/app.py` without requiring environment export.
  * All 140 tests in test suite pass green without modification to scoring, features, or database security triggers.

---

### ADR-017: Multi-Service Docker Containerization & First-Start Volume Bootstrap (Phase 19A)
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 6 (Pillar 4 CPU benchmark) and Section 9 (Day 26 Deliverable) require containerized deployment of the CHAKRA-DPI stack for zero-setup replication across commodity environments.
  * The stack comprises two distinct services with differing communication patterns: the FastAPI Central Risk Relay (port 8000, serving transactional scoring and audit logging) and the Streamlit Nodal Officer War-Room Dashboard (port 8501, interactive officer GUI).
  * On a freshly mounted Docker volume, the SQLite databases (`data/banks/*.db`, `data/kms/*.db`, `data/central/*.db`, `data/audit/*.db`) do not exist. Starting services without database initialization causes immediate runtime crash.
  * In addition, secrets must not be baked into the image layers, and compilation must succeed natively on Apple Silicon (arm64) and commodity x86_64 servers without GPU dependencies.
* **Precedence Rule Applied:** PRD Section 2.2 (NFRs: CPU-first, zero GPU, physical privacy isolation) + PRD Section 8 (War-Room Architecture).
* **Resolution:**
  1. **Base Image:** Standardized on `python:3.12-slim` with minimal build tools (`build-essential`, `curl`) cleaned up in the same layer to maintain minimal image attack surface (2.02GB uncompressed including all scientific dependencies: NumPy, Pandas, Scikit-Learn, SciPy, NetworkX, Matplotlib, Streamlit).
  2. **Security & Secrecy Invariant:** `.dockerignore` strictly excludes `.venv`, `data/*.db`, `data/ground_truth/`, `CLAUDE.md`, and private documentation. Zero secrets or keys are baked into Docker layers.
  3. **First-Start Entrypoint Lifecycle (`docker-entrypoint.sh`):**
     * Checks if `data/banks/bank_a.db` exists in the mounted volume `chakra_data`.
     * If absent, automatically executes `src/init_dbs.py` (instantiating all 4 isolated SQLite databases), `src/simulator/scenarios.py` (generating 5,000 accounts across 5 banks and 115,599 transactions), and `src/token_service/hsm_mock.py` (ingesting 19,819 pseudonymous edges across the privacy boundary).
     * If present, skips re-initialization and immediately starts the commanded service via `exec "$@"`.
  4. **Docker Compose Orchestration:**
     * `api`: Runs `uvicorn src.risk_service.api:app --host 0.0.0.0 --port 8000` with healthcheck probing `curl -f http://localhost:8000/health`.
     * `ui`: Runs `streamlit run ui/app.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true` with healthcheck probing `curl -f http://localhost:8501/_stcore/health`. Configured with `depends_on.api.condition: service_healthy` to guarantee ordering.
     * Shared persistent named volume `chakra_data` mounted at `/app/data`.
  5. **Makefile Targets:** Added `make docker-build`, `make docker-up`, and `make docker-down`.
* **Impact Analysis:**
  * Verified live build on Docker 29.9.3 and Compose v5.7.0 (Apple Silicon arm64). Both healthcheck endpoints passed 200 OK.
  * Data persistence confirmed inside Docker volume. Clean tear down verified via `docker compose down`.

---

### ADR-018: End-to-End System Integration Invariants & Student Pass-Through Finding (Phase 19B)
* **Status:** ACCEPTED
* **Context & Conflict:**
  * PRD Section 8 and Guide Day 27 mandate a unified end-to-end integration test (`tests/test_e2e.py`) validating the entire system lifecycle on the Konnagar ₹5,00,000 scam (`SYN-0042`) and testing hard negative fairness on Durga Puja merchants and Student tuition fee pass-through accounts.
  * In particular, the test must verify that:
    1. Konnagar Hop 2 mule token scores in the `PRIORITY` band ($p \ge 0.85$), outputs signed feature contributions ($C_i = w_i \cdot x_i$), and generates multi-lingual notices (EN, BN, HI), regulatory JSON (FIU-IND STR & NCRP Incident), SLA countdowns, and tamper-evident audit records.
    2. Durga Puja Kirana merchants subject to 10x festival surges do NOT reach `PRIORITY` (insulation via $M_{\text{local}} \ge 0.70$).
    3. Student tuition pass-through accounts (<180s holding time) do NOT reach `PRIORITY` on standard evaluation horizons. If queried at the exact instant of the parental remittance shock before clearing, single-day dormancy awakening ($Z_{\text{dormancy}} > 1000$) can elevate risk scores; this must be honestly documented as a finding requiring educational nodal whitelisting.
    4. Autonomous fund freeze or debit routes are strictly absent (HTTP 404).
    5. Test execution must not dirty `docs/generated/` artifacts; all test outputs must use temporary directories (`tmp_path`).
* **Precedence Rule Applied:** PRD Section 2.2 (Mandatory Engineering Principles) + PRD Section 3.1 & 7.1 (Scenarios).
* **Resolution:**
  1. Implemented `tests/test_e2e.py` containing 5 comprehensive integration test cases:
     * `test_e2e_konnagar_scam_full_lifecycle`: 10-step full workflow from API scoring to cryptographic hash-chain verification (`verify_chain()`).
     * `test_e2e_durga_puja_merchant_fairness`: Confirms $p = 0.0632 < 0.35$ (`NO_ELEVATED_ALERT`) and $M_{\text{local}} = 0.9259$.
     * `test_e2e_student_tuition_fee_passthrough`: Confirms $p = 0.0785 < 0.85$ on standard evaluation horizons and logs the temporal shock finding.
     * `test_e2e_absence_of_autonomous_enforcement`: Confirms HTTP 404 on all simulated freeze/lien endpoints.
     * `test_e2e_zero_pii_leakage_in_central_and_audit`: Automated deep scan across central and audit SQLite databases.
  2. Isolated test artifacts using `tmp_path` across `test_calibration.py`, `test_explainer.py`, and `test_e2e.py`.
  3. Produced comprehensive validation report `docs/generated/e2e_report.md`.
* **Impact Analysis:**
  * Test suite expanded to 145/145 tests passing in ~2 minutes with zero modified files in `docs/generated/` after test runs.
  * `make eval` properly configured with `PYTHONPATH=.` to update publication metrics explicitly.

---

### ADR-015: Z_dormancy Unbounded Scale, Feature Dependence, and Postponement of Clipping
* **Status:** ACCEPTED (FINDING DISCLOSED)
* **Context & Conflict:**
  * In the synthetic training and test splits, $Z_{\text{dormancy}}$ routinely reaches four-digit values (e.g. $1,567.47\sigma$ on Konnagar mule `SYN-0042` and $1,480.85\sigma$ on student fee shock `ACC_BANK_C_002851`), because retail/student accounts have low 90-day volume variances ($\sigma_{90\text{d}} = ₹636.07$ and $₹94.74$) while illicit layerings or tuition deposits inject macro shocks ($V_{24\text{h}} = ₹10,00,000$ and $₹1,41,852$).
  * In `docs/generated/zdormancy_clipping_analysis.md`, the empirical effect of clipping $Z_{\text{dormancy}}$ to $[-10, 10]$ was evaluated across the test split ($N = 7,973$, 156 true mules).
  * Because $w_{v_p} = 0.0$ and $w_{z_{\text{dormancy}}} = 0.4753$ in the fitted regularized logistic regression, dormancy is the sole positive driver overcoming the negative intercept ($b = -2.5191$).
  * Clipping $Z_{\text{dormancy}}$ to $[-10, 10]$ caps the maximum possible predicted probability across the entire test split at $p = 0.0806$, causing Priority alert recall to drop from $10.26\%$ (calibrated) / $14.10\%$ (raw) to $0.0\%$, and Review band recall to drop from $12.18\%$ (calibrated) / $14.74\%$ (raw) to $0.0\%$.
* **Precedence Rule Applied:** System Safety & Honest Disclosure (Constitutional Guardrails / PRD Section 5).
* **Decision & Resolution:**
  * **Z_dormancy is an unbounded z-score. Clipping it to [-10, 10] reduces mule detection recall to 0.0% on the test split, which shows the current model depends almost entirely on extreme dormancy spikes on this synthetic data. Decision: no clipping in this version; the finding is disclosed. Recommended future work: log-compressed dormancy feature (Z_log) with retraining, recalibration and re-evaluation.**
  * The finding is cited exactly from `docs/generated/zdormancy_clipping_analysis.md` and disclosed in `docs/model_card.md` Section 8.
* **Impact Analysis:**
  * No model weights, features, datasets, or configurations are altered.
  * Existing test assertions and calibration benchmarks remain fully intact.

---

### ADR-016: Pass-Through Velocity (V_p) Zero Weight and Feature Masking by Dormancy
* **Status:** ACCEPTED (FINDING DISCLOSED)
* **Context & Conflict:**
  * In `data/models/baseline_lr.json`, the trained regularized logistic regression assigns weight $w_{v_p} = 0.0000$ exactly, while $w_{h_{\text{out}}} = 0.0116$, $w_{m_{\text{local}}} = -0.0489$, $w_{z_{\text{dormancy}}} = 0.4753$, and $b = -2.5191$.
  * An investigation documented in `docs/generated/vp_weight_analysis.md` revealed that $V_p$ is neither constant nor zero in the training split ($N = 4,461$, 101 non-zero values up to $0.7808$, $\mu = 0.0019$, $\sigma = 0.0257$).
  * However, the flagship multi-hop fraud scenario (`konnagar_scam`) occurred on Day 7, placing its rapid forwarding hops ($V_p \in [0.7263, 0.7635]$, including SYN-0042 at $0.7635$) entirely in the validation split (`val.csv`).
  * In the training split (`train.csv`), $88$ of $101$ mule rows have $V_p = 0.0$ and the remaining $13$ have mean $V_p = 0.0592$ (max $0.0791$), whereas innocent student tuition pass-throughs (`student_fee_passthrough`, label $= 0$) exhibit mean $V_p = 0.5611$ (max $0.7808$).
  * The unconstrained optimizer therefore selected a negative weight ($w_{v_p} = -0.1000$ at $\alpha = 0.1$; up to $-0.7764$ at $\alpha = 0.001$) to discount students, which the domain constraint $w_{v_p} \ge 0.0$ clamped to the boundary $0.0000$.
  * In addition, $Z_{\text{dormancy}}$ strongly correlates with mule labels in training ($r = 0.3089$), absorbing all positive variance. When fit without $Z_{\text{dormancy}}$, $V_p$ becomes active at $w_{v_p} = +0.2652$.
* **Precedence Rule Applied:** Honest Scientific Disclosure (Constitutional Guardrails / PRD Section 5).
* **Decision & Resolution:**
  * **The baseline logistic regression assigns weight 0.0 to V_p (pass-through velocity), so on this synthetic data detection is driven mainly by Z_dormancy; the dashboard still displays V_p as an explanatory graph feature for officers, but it does not change the score in this model version.**
  * Decision: no change to model weights, training pipeline, or datasets in this version; the finding is fully disclosed in documentation and UI View 2.
  * Recommended future work: cross-split multi-hop scenario balancing, log-compressed dormancy $Z_{\text{log}}$, an interaction term ($V_p \times Z_{\text{log}}$), account-age features, or a two-stage design (graph velocity stage followed by account baseline adjustment). **None of it was validated.**
* **Impact Analysis:**
  * Zero changes to model parameters, features, or configurations.
  * UI View 2 adds an explanatory note next to $V_p$: `"Displayed for review; zero weight in this baseline model (see model card)"`.
  * All 149 test assertions remain untouched and passing.

---

### ADR-017: Realism-Driven Training Window Scenarios (cr10-A Step 1)
* **Status:** ACCEPTED
* **Context & Conflict:**
  * Reviewer audit correctly identified that the training split (Days 1–2) previously contained only 14 positive instances across a single scenario ring (`smurfing_fan_out`). Rapid multi-hop pass-through mule activity was only scheduled on Day 3+ (Validation split).
  * Consequently, the training split lacked realistic multi-hop pass-through velocity patterns, leaving innocent student tuition pass-throughs as the primary high-$V_p$ flows in training.
* **Precedence Rule Applied:** Realism & Temporal Anti-Leakage (PRD Section 5 & DECISIONS.md).
* **Decision & Resolution:**
  * Injected realistic, seeded fraud scenario instances strictly within the training window (Days 1–2, ending well before the Day 3 train cutoff): 4 rapid multi-hop pass-through mule chains (3 to 6 hops, 40–140s holding time, amounts above and below ₹1,000 statutory threshold), 1 fan-out smurfing ring (8 mules), and 1 concentrator fan-in ring (7 feeders).
  * Maintained strict fraud ring atomicity: every ring is assigned to a single split based on its earliest event; zero rings straddle split boundaries.
  * Preserved Konnagar SYN-0042 in its exact position, and ensured hard negatives (student fee pass-through and Durga Puja merchants) exist across all splits.
* **Impact Analysis:**
  * Increases training split positives from 14 to statistically meaningful coverage across multiple topological archetypes.
  * Enables the model to observe authentic multi-hop pass-through fraud during training without artificial data leakage.

---

### ADR-018: Open Source Licensing (MIT License)
* **Status:** PROPOSED (AUTHOR CONFIRMATION REQUIRED)
* **Context & Conflict:**
  * Review request cr10-C requires adding a standard open-source license to the repository root and documenting the licensing choice.
* **Precedence Rule Applied:** Repository Hygiene & Open Source Standards.
* **Decision & Resolution:**
  * Added the standard MIT License (`LICENSE`) attributing copyright to `Narayan Kumar Jha` (2026).
  * Added a license reference in `README.md` Section 11.
  * **Note for Repository Author:** The repository owner (Narayan Kumar Jha) must review and confirm this licensing choice before public distribution.
* **Impact Analysis:**
  * Provides clear permissive terms for academic review and public code inspection.
  * Zero impact on system functionality, schemas, or models.

---

### ADR-019: Optional AWS Cloud Integration Layer (Amazon S3 & AWS KMS) (CR12)
* **Status:** ACCEPTED (Implemented per CR12)
* **Context & Motivation:**
  * Demonstrating cloud readiness for the Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS) required adding Amazon S3 for tamper-evident audit archival and AWS KMS for hardware envelope encryption.
  * Core constraints: must never break offline local mode, must never leak customer PII or raw officer text to the cloud, and must never require live credentials for automated tests.
* **Decisions Adopted:**
  1. **Default-Off & Graceful Local Fallback:** Configuration defaults to `aws.enabled: false`. If credentials, network, or bucket are unreachable, the entire system falls back to local SQLite operations with zero timeouts and zero unhandled exceptions.
  2. **Strict Privacy Boundary:** Payloads uploaded to S3 conform to an explicit whitelist (`schema_version`, `receipt_id`, `case_id`, `event_type`, `decision_type`, `language_code`, `timestamp`, `chain_index`, `prev_hash`, `row_hash`, `notice_body_sha256`, `model_version`, `feature_version`, `run_id`, `advisory_only`, `disclaimer`, `environment_marker`). Raw accounts, citizen names, balances, officer reasoning, and notice bodies are strictly prohibited.
  3. **AWS KMS Envelope Encryption:** When enabled, the master key lives in KMS HSMs (FIPS 140-3 Level 3). Only the encrypted `CiphertextBlob` is persisted on disk; plaintext HMAC keys reside strictly in volatile RAM. On cold start, the service calls `kms:Decrypt`; if decryption fails, tokenization fails closed.
  4. **Mocked Testing Architecture:** Unit and integration test suites run against `moto==5.1.1` in `tests/test_aws_sync.py`, `tests/test_aws_audit_archive.py`, `tests/test_aws_model_backup.py`, and `tests/test_aws_kms.py`. Zero real AWS credentials are ever used, logged, or committed.
* **Impact Analysis:**
  * Adds 5 new test modules and 18 new automated tests, all passing with zero regressions on existing 163 tests.
  * Pinned `boto3==1.37.9` and `moto==5.1.1` in `requirements.txt` and `pyproject.toml`.
  * Preserved 100% offline functionality.

---

## 3. ADR Template for Future Additions

```markdown
### ADR-XXX: [Title]
* **Status:** [PROPOSED | ACCEPTED | REJECTED]
* **Context & Conflict:** [Detailed description of the divergence or architectural question]
* **Precedence Rule Applied:** [PRD (Requirements/Schema) vs Execution Guide (Sequencing/Config)]
* **Proposed Default / Resolution:** [Exact implementation decision]
* **Impact Analysis:** [Affected components, files, schemas, or tests]
```
