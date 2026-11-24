# Demo Dashboard Comprehensive Walkthrough Report

**Generated:** 2026-11-24  
**Environment:** Streamlit AppTest (`ui/app.py`), Python 3.12, macOS  
**Dataset & Configuration:** `seed=42`, `configs/simulation_v1.yaml`, dev size (5,005 accounts, 26,569 transactions, 7,973 test edges)  
**State:** Clean post-reset state (`scripts/reset_demo.sh`)

---

## 1. Executive Summary

A programmatic walkthrough of all four operational dashboard consoles was executed against the clean demo state using Streamlit's official testing framework (`streamlit.testing.v1.AppTest`) and automated inspection scripts.

| Console / View | Loads Without Errors? | SYN-0042 Appears? | Risk Score & Band | Lien Math Shown (₹85k vs ₹2.5k)? | Interactive Verification / Toggle Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **View 1: Privacy Boundary Inspector** | **YES** | N/A *(System-wide)* | N/A *(System-wide)* | N/A *(System-wide)* | **PASS**: Live Zero-PII Leakage Audit button verified 0 leaks across 1,191,462 cells |
| **View 2: Nodal Officer War-Room Desk** | **YES** | **YES** | `0.9892` (`PRIORITY`) | **YES** (₹85,000.00 vs ₹2,500.00) | Full triage dossier, graph topology, and lien calculator render accurately |
| **View 3: Vernacular Notice & SLA Desk** | **YES** | **YES** | `0.9892` (`PRIORITY`) | **YES** (₹85,000.00 vs ₹2,500.00) | **PASS**: EN/BN/HI toggle renders Bengali & Hindi scripts; Hash chain auto-verifies |
| **View 4: Evaluation & Governance Lab** | **YES** | N/A *(Model-level)* | N/A *(Model-level)* | N/A *(Model-level)* | **PASS**: Reliability diagrams, PR curves, and 14 real evaluation metrics displayed |

---

## 2. Detailed View-by-View Walkthrough

### View 1: Scenario & Privacy Boundary Inspector
- **Loads without errors:** **YES** (`app_test.run()` completed with zero uncaught exceptions).
- **Purpose:** Demonstrates cross-bank privacy boundaries, cryptographic HMAC tokenization, blind spot analysis, and live PII audit.
- **SYN-0042 Appearance:** Not applicable (View 1 inspects aggregate system-wide data isolation across 5 banks rather than single triage cases).
- **Lien Math:** Not applicable (surgical lien calculator is located in Views 2 and 3).
- **Live Zero-PII Audit Button:**
  - Label: `🔍 Run Live Zero-PII Leakage Audit` (`st.button`).
  - Output when triggered:
    > `✅ ZERO-PII INTEGRITY VERIFIED (PASS) — Deep audit of 1,191,462 database cells across 8 tables completed in 185.9ms. Zero raw account IDs, zero customer names, and zero balance figures leaked into central storage.`
  - Audit verifies:
    1. Zero raw account numbers in central storage.
    2. Zero citizen customer names in central tables.
    3. Zero INR balance figures in cross-bank edge tables.
- **Key Rotation Inspector:**
  - Ephemeral Key Rotation toggle inspects 24-hour overlap window, active epoch IDs (`EPOCH-42-0001` / `EPOCH-42-0002`), and deterministic HMAC derivation.

---

### View 2: Nodal Officer War-Room Desk
- **Loads without errors:** **YES** (`app_test.run()` executed cleanly).
- **SYN-0042 Case Appearance:** **YES**.
  - Dropdown selector contains and defaults to case `SYN-0042` (Target Pseudonymous Token: `fd3e89a0c32e...61d6dc`).
- **Risk Score & Band:**
  - **Calibrated Risk Score ($p$):** `0.9892`
  - **Risk Band:** `PRIORITY` (exceeds $p \ge 0.85$ threshold)
  - **Risk Band Status:** `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`
- **Surgical Lien Calculator:**
  - **Total Account Ledger Balance:** `₹85,000.00`
  - **Surgical Disputed Lien Amount:** `₹2,500.00` (2.94% restricted)
  - **Preserved Livelihood Fund:** `₹82,500.00` (97.06% preserved)
  - **Legacy Contrast Metric:** Displays `₹85,000.00` under *Legacy Blanket Freeze Contrast (100% Frozen - Prohibited)*.
- **Graph & Behavioral Features:**
  - **Pass-Through Velocity ($V_p$):** `0.7635` *(Annotated with mandatory disclaimer: "Displayed for review; zero weight in this baseline model (see model card)")*
  - **Dormancy Surge ($Z_{\text{dormancy}}$):** `1567.5σ` (Risk contribution: `+7.0744`)
  - **Merchant Stability ($M_{\text{local}}$):** `0.6244` (Protective contribution: `-0.0266`)
  - **Dispersal Entropy ($H_{\text{out}}$):** `0.0000` (Single exit hop)
  - **Participating Banks:** 2 of 5 banks visible in cross-bank mule trail (Blind-spot resolved).

---

### View 3: Vernacular Notice & RBI SLA Desk
- **Loads without errors:** **YES** (`app_test.run()` executed cleanly).
- **SYN-0042 Case Appearance:** **YES** (Case selector displays and evaluates `SYN-0042`).
- **Lien Math:**
  - **Total Ledger Balance:** `₹85,000.00`
  - **Surgical Disputed Lien:** `₹2,500.00`
  - **Unrestricted Livelihood Fund:** `₹82,500.00`
- **Vernacular Notice Language Toggle (EN / BN / HI):**
  - Radio options: `English (EN)`, `বাংলা (Bengali - BN)`, `हिन्दी (Hindi - HI)`.
  - **English (EN):** Renders statutory notice with formal legal disclosure ("Notice of Temporary Disputed Transaction Lien", Section 43A IT Act & RBI Master Direction).
  - **Bengali (BN):** Renders authentic Bengali text (1,072 Bengali script characters in Unicode range `U+0980`–`U+09FF`), including:
    - Title: `সাময়িক বিরোধ লেনদেন নোটিশ (Notice of Temporary Disputed Transaction Lien)`
    - Body: `প্রিয় গ্রাহক ... আপনার অ্যাকাউন্টের ₹85,000.00 ব্যালেন্সের মধ্যে শুধুমাত্র বিরোধপূর্ণ লেনদেনের ₹2,500.00 টাকার উপর একটি অস্থায়ী লিয়েন ধার্য করা হয়েছে।`
  - **Hindi (HI):** Renders authentic Hindi text (973 Devanagari characters in Unicode range `U+0900`–`U+097F`), including:
    - Title: `अस्थायी विवादित लेन-देन ग्रहणाधिकार सूचना (Notice of Temporary Disputed Transaction Lien)`
    - Body: `प्रिय ग्राहक ... आपके खाते की कुल ₹85,000.00 शेष राशि में से केवल विवादित लेन-देन ₹2,500.00 पर एक अस्थायी ग्रहणाधिकार (Lien) लगाया गया है। शेष ₹82,500.00 पूरी तरह से सुरक्षित है।`
- **Statutory 60-Day SLA Timeline:**
  - Interactive day simulation slider (0 to 75 days) dynamically updates statutory stages:
    - **Day 0:** Dispute Notice Served (`Days Elapsed: 0.0 d`)
    - **Day 20 (Customer Due):** `20.0 d left` (Customer submission deadline)
    - **Day 30 (Bank Decision Due):** `30.0 d left` (Internal ombudsman evaluation)
    - **Day 60 (LEA Statutory Ceiling):** `60.0 d left` (Mandatory automated lien lift if no formal LEA charge sheet)
- **Cryptographic Hash-Chain Verification:**
  - **Status Display:** On render, `data_service.verify_grievance_chain()` verifies all entries against `GENESIS_PREV_HASH`.
  - **Verification Banner:**
    > `✅ CRYPTOGRAPHIC HASH CHAIN VERIFIED: All grievance and disagreement records link flawlessly to the genesis block via SHA-256(prev_hash || payload). Zero tampering detected.`
  - **Interactive Commit:** Tested submitting customer objection (`GRIEV-08729E0A77C64961`). Successfully appended block with SHA-256 link to previous block hash `ccbdef167a66adb6...`. Re-verification passed immediately.

---

### View 4: Evaluation & Governance Laboratory
- **Loads without errors:** **YES** (`app_test.run()` executed cleanly).
- **Charts Displayed:**
  1. Calibration Curve (Reliability Diagram) comparing Uncalibrated vs. Platt Scaled vs. Isotonic.
  2. Precision-Recall Curve showing operation threshold operating points.
  3. Interactive Hard-Negative Student & Merchant Stress Test slider (0.5x to 3.0x surge).
- **Real Numbers Displayed (Selected 3 Required + Full Metric Table):**
  - **Number 1 (Ingestion Throughput):** `~228,948 edges/s` (at 50,000 transaction load)
  - **Number 2 (Priority Precision):** `100.0%` (0 false priority alerts on test split)
  - **Number 3 (Platt Scaled ECE):** `0.22%` ($0.002242$)
  - *Additional verified metric cards:*
    - **Priority Alert Volume:** `16` (0.20% of test split)
    - **Priority Recall:** `10.3%` ($F_1 = 0.186$)
    - **Review Alert Volume:** `5` (0.06% of test split)
    - **Safe Accounts (No Alert):** `7,952` (99.74% of test split)
    - **Raw Uncalibrated ECE:** `7.87%`
    - **Isotonic Regression ECE:** `0.52%`
    - **Brier Score (Platt):** `0.0012` (Log-loss: `0.027`)
    - **Node Query Latency (p95):** `0.140 ms` ($p_{50} = 0.123\text{ ms}$, $p_{99} = 0.159\text{ ms}$)
    - **Scoring Latency (p95):** `0.140 ms`
    - **Emergency Revocation Latency (p95):** `0.683 ms`
    - **Hard Negative Stress Test at 1.0x Surge:** `0 / 433` false priority alerts (0.0%, Mean $p = 0.9976$)

---

## 3. Numbers Displayed in the UI vs. `docs/generated/` Reports

Every number displayed across all 4 views was cross-referenced against files in `docs/generated/`. The following differences and provenance notes were identified:

1. **Platt Scaled ECE on Test Split (`0.22%` vs `1.53%`):**
   - **View 4 displays:** `0.22%` ($0.002242$). This matches `docs/generated/calibration/calibration_metrics.json` (`test.platt.ece: 0.002242`).
   - **`eval_report.md` / `README.md` cite:** `ECE = 1.53%` ($0.01529$).
   - **Explanation:** In `eval_report.md` (and `detection_metrics.json`), ECE is computed using 10 uniform probability bins across $[0, 1]$ via `eval_pillar1`. In `calibration_metrics.json` and View 4, ECE is computed via quantile binning from `scikit-learn` calibration curve. Both are real calculations from the test set, but reflect different binning methods.
2. **Review Alert Volume (`5` vs `19`):**
   - **View 4 displays:** `Review Alert Volume = 5` accounts.
   - **`detection_metrics.json` reports:** `recall_review = 0.1218` on 156 mules ($\approx 19$ cumulative mules).
   - **Explanation:** `detection_metrics.json` reports cumulative metrics for $p \ge 0.35$ (which includes both Priority alerts $p \ge 0.85$ and Review alerts). View 4 displays the disjoint review bucket $p \in [0.35, 0.85)$ (3 true mules + 2 false reviews = 5 total alerts).
3. **Scoring Latency (`0.140 ms` vs `171.6 ms`):**
   - **View 4 displays:** `End-to-End Scoring Latency (p95) = 0.140 ms`.
   - **`docs/generated/cpu_benchmark_report.md` reports:** `171.6 ms` ($p_{95}$).
   - **Explanation:** View 4 pulls `node_query_latency_ms` ($0.1404\text{ ms}$) from `cpu_benchmark.json` representing pure CPU in-memory graph feature retrieval and logistic regression inference. The `171.6 ms` in `cpu_benchmark_report.md` measures full HTTP round-trip latency through FastAPI including network socket serialization and SQLite disk I/O.
4. **Ingestion Throughput (`~228,948 edges/s` vs `225,600.6 edges/s`):**
   - **View 4 displays:** `~228,948 edges/s`.
   - **`README.md` Section 7.4 cites:** `225,600.6 edges/s`.
   - **Explanation:** View 4 reads `throughput_50k: 228948.6` directly from the freshly generated `docs/generated/evaluation/cpu_benchmark.json` (measured on the local Apple Silicon test machine). The README cites an earlier run ($225,600.6$).

---

## 4. Scan for Overclaim Words in UI Codebase

A search was conducted across all files in `ui/` (`app.py`, `data_service.py`, `views/*.py`) for prohibited overclaim terms:

| Prohibited Term | Occurrences Found in UI Labels / User-Facing Text | Findings & Notes |
| :--- | :---: | :--- |
| **`FIPS`** | **0** | No occurrences. The mock software HSM is clearly labeled as synthetic in the sidebar and View 1. |
| **`mathematical proof`** | **0** | No occurrences. Formal verification is correctly described as empirical hash-chain validation and test coverage. |
| **`real-time`** | **0 in UI labels** *(1 in docstring)* | Found 1 internal docstring in `ui/data_service.py:432` (`"""Execute the real-time deep zero-PII scan across all databases."""`). Zero user-facing UI labels use the term. |
| **`anonymous` / `anonymity`** | **0** | No occurrences. The UI strictly and consistently uses **`pseudonymous`** across all labels, tooltips, and table headers. |
| **`Calibrated`** | **Controlled / Disclaimed** | Appears in View 4 ("Platt Calibrated Probabilities", "Raw Uncalibrated ECE") and View 3 ("Calibrated risk score"). In all instances, it is accompanied by the mandatory risk band status tag `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` as specified by system governance rules. |

---

## 5. Observations on Empty, Broken, or Inconsistent UI State

1. **Initial Post-Reset State for `advisory_cases`:**
   - When `scripts/reset_demo.sh` executes, it purges all prior entries in `data/central/risk_relay.db` (`advisory_cases` and `sla_clock_events`).
   - If a user launches the Streamlit dashboard immediately following a reset *before* invoking any scoring API call or running the integration tests, the `advisory_cases` table is empty.
   - Views 2 and 3 implement a defensive fallback (`if not cases: case_ids = ["SYN-0042"]`) that synthesizes the Konnagar case parameters on the fly so the dashboard never crashes. However, scoring `fd3e89a0c32e...` once persists the official database record into `risk_relay.db`.
2. **View 3 Grievance Form Validation:**
   - Clicking `Commit Disagreement to Hash-Chain` with an empty evidence text box displays: `Please enter a dispute statement or evidence description` (proper client-side form validation).
3. **Scoring Latency Metric Label Ambiguity:**
   - View 4 displays `End-to-End Scoring Latency (p95) = 0.140 ms`. This is actually the in-memory feature extraction and inference latency. To avoid misunderstanding by auditors expecting HTTP round-trip latency, this metric could be labeled `Graph + Inference Latency (CPU)` in future revisions.
4. **V_p Zero Weight in Baseline Model:**
   - In View 2, `Pass-Through Velocity (V_p)` displays `0.7635` for case `SYN-0042` with high visual prominence. The newly added caption `Displayed for review; zero weight in this baseline model (see model card)` clearly informs the officer that the model score is driven primarily by $Z_{\text{dormancy}}$, preventing misattribution.
