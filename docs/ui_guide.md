# CHAKRA-DPI: Nodal Officer War-Room Dashboard Guide

**Version:** 1.0.0 (Phase 15 / PRD Section 8)  
**Target Audience:** Bank Nodal Officers, Hackathon Evaluators, Law Enforcement Liaison Officers  
**Mandatory Legal Notice:** **ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions.**  

---

## 1. Overview & Architecture

The **CHAKRA-DPI War-Room Dashboard** (`ui/app.py`) provides an interactive, visual console for compliance and nodal officers to audit cross-bank financial contagion, inspect zero-PII boundary transformations, evaluate algorithmic risk evidence, and manage statutory deadlines (reference - needs legal review: PMLA Section 12AA and RBI Annex III).

```
  ┌─────────────────────────────────────────────────────────────────┐
  │ ⚠️ ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions │
  └─────────────────────────────────────────────────────────────────┘
                                   │
      ┌────────────────────────────┴────────────────────────────┐
      ▼                                                         ▼
[View 1: Privacy Boundary]                              [View 2: Officer Desk]
 Dual-Pane Raw vs Pseudonymous                           Case SYN-0042 Evidence
 Live Zero-PII Leakage Scan                              Signed Feature Weights
 Ephemeral Key Rotation                                  Human Concurrence Logs
                                   │
      ┌────────────────────────────┴────────────────────────────┐
      ▼                                                         ▼
[View 3: Vernacular Notices]                            [View 4: Governance Lab]
 Multilingual Letters (EN/BN/HI)                         3-Pillar Validation
 Surgical Disputed Lien Math                             PR-AUC & Calibration Curves
 60-Day Cumulative Statutory Clock                       Durga Puja Hard Negative Test
```

### Operational Modes
1. **Standalone Mode (Default):** Runs directly on any laptop or demo workstation with one command (`streamlit run ui/app.py`). Queries isolated bank and central SQLite stores in-process without network overhead.
2. **FastAPI Service Mode:** Connects to the live central service at `http://localhost:8000` to fetch real-time graph telemetry, coverage ratios, and case dossiers.

---

## 2. View 1: Scenario & Privacy Boundary Inspector

View 1 establishes automated zero-PII scan verification on synthetic data that **NO raw citizen identifiers, customer names, or account balances** ever cross from commercial bank firewalls into central risk intelligence.

### Key Components
1. **Scenario Selector:**
   * **Konnagar ₹5,00,000 Scam (Case `SYN-0042`):** 5-hop rapid layering chain exiting to unjoined Bank D. Demonstrates surgical proportional lien (₹2,500 lien vs ₹85,000 balance).
   * **Smurfing / Fan-Out Dispersal Ring:** 15-target automated fragmentation ring demonstrating elevated entropy ($H_{\text{out}}$).
   * **Durga Puja Kirana Festival Surge:** 10x festive commerce spike demonstrating local merchant protection ($M_{\text{local}}$) and zero false alerts.
   * **Unjoined Bank Leakage:** Inter-bank layering escaping into unjoined regional banks (Bank D, Bank E) demonstrating institutional blind-spot tagging.
2. **Dual-Pane Boundary Window:**
   * **LEFT PANE (Bank-Local Domain):** Displays raw core-banking records inside the firewall (`ACC_BANK_A_...`, `Synth_Rohit_De`, `₹5,00,000.00`, balance figures).
   * **RIGHT PANE (Central Relay Domain):** Displays exact records ingested into the central multigraph (64-character HMAC token, compressed weight $w(e) = \log(1+\text{Amt})$, $\Delta t$ inter-arrival seconds, channel, epoch ID).
3. **Cryptographic Boundary Policy Table:** Field-by-field audit detailing why each attribute is **BLOCKED**, **TRANSFORMED**, or **ALLOWED**.
4. **Live Zero-PII Leakage Audit:** One-click automated deep scan querying 3.7+ million database cells across all central tables against 5,005 local accounts with real-time pass/fail metric cards.
5. **Ephemeral Key Rotation Inspector:** Visualizes 24-hour epoch transitions, proving 0.0% string collision, active dual-key overlap bridging, and complete post-window forward secrecy.

---

## 3. View 2: Nodal Officer War-Room Desk & Proportionality Calculator

View 2 serves as the primary investigative and compliance adjudication interface for authorized nodal officers (reference - needs legal review: PMLA Section 12AA and RBI Annex III).

### Key Components
1. **Case Triage & Metadata Dossier:**
   * **Case Identifier:** Examines flagged incidents (default flagship `CASE SYN-0042`).
   * **Target Token:** 64-character SHA-256 HMAC hash preserving bank customer anonymity.
   * **Risk Band Status Label:** Displays current model governance tier (`CALIBRATED_UNVERIFIED_ADVISORY_ONLY` vs `UNCALIBRATED`) directly next to the score.
   * **Network Coverage Ratio:** Reports participating bank coverage (e.g. 2/5 banks) with automatic partial visibility warnings if illicit flows touch unjoined institutions.
2. **Signed Feature Contributions ($C_i = w_i \cdot x_i$):**
   * **Linear Additive Decomposition:** Isolates the exact mathematical push of each graph metric: $+V_p$ (Velocity), $+Z_{\text{dormancy}}$ (Dormancy volume spike), $+H_{\text{out}}$ (Dispersal entropy), and $-M_{\text{local}}$ (Local merchant stability factor).
   * **Demographic Attribute Blocklist:** Verifies that gender, religion, caste, language, and location are excluded from risk calculations.
3. **2-Hop Subgraph Neighborhood:**
   * Tabulates the multi-hop topological flow surrounding the suspect token, showing distance, degree, and transaction volumes.
4. **Surgical Proportional Lien & Livelihood Calculator:**
   * **Interactive Controls:** Account Ledger Balance (default ₹87,500), Disputed Flow (default ₹2,500), Proposed Restrictive Hold, and Merchant Business Tier.
   * **Output Metrics (Display Only):**
     * **Unrestricted Livelihood Balance:** ₹85,000.00 (97.14% preserved for rent, rations, and daily survival).
     * **Surgical Disputed Lien:** ₹2,500.00 (2.86% restricted, isolated exclusively to the traced illicit flow).
     * **Legacy Blanket Freeze Contrast:** ₹87,500.00 (100% frozen — disproportionate; reference - needs legal review: Article 14).
   * **Dynamic Proportionality Warnings:**
     * Triggers violation alert if proposed hold exceeds the disputed flow by >10%.
     * Triggers merchant protection alert if account is a high-repeat-patron local kirana.
   * **Officer Constitutional Safeguard Directive:** Explicitly notes that the human officer decides, and that a blanket freeze is NOT what the system recommends.
5. **Human Officer Review & Hash-Chained Audit Ledger:**
   * Nodal officers log their findings (`REFER_BANK_LEA`, `REQUEST_CUSTOMER_EXPLANATION`, `NO_ACTION`).
   * Appends immutable records to `compliance_ledger.db` with cryptographic SHA-256 hash chaining.

---

## 4. View 3: Vernacular Notice & Statutory SLA Desk

View 3 bridges technical algorithmic detection with humane customer communications and statutory timeline enforcement (reference - needs legal review: PMLA Section 12AA, RBI Draft KYC Directions 2026 Annex III, and Article 14 safeguards).

### Key Components
1. **Surgical Proportional Lien Panel:**
   * Demonstrates the proportional split: Total Account Ledger Balance (e.g. ₹87,500) vs Disputed Inflow (e.g. ₹2,500).
   * **Unrestricted Livelihood Fund:** ₹85,000 remains fully accessible for daily living expenses, groceries, and medicine.
   * **Surgical Disputed Lien:** ₹2,500 held provisionally without freezing the citizen's broader livelihood.
   * Explicitly displays the constitutional safeguard banner: *"DISPLAY ONLY — THE CHAKRA-DPI SYSTEM NEVER PLACES LIENS OR FREEZES ACCOUNTS AUTONOMOUSLY."*
2. **Statutory 60-Day SLA Timeline Tracker:**
   * Visualizes the 4 statutory stages (reference - needs legal review: RBI Annex III):
     * **Day 0 ($t_0$):** Advisory Generated & Logged.
     * **Day 20 ($d_{20}$):** Customer Explanation & Evidence Due Date.
     * **Day 30 ($d_{30}$):** Bank Internal Review & Decision Deadline.
     * **Day 60 ($d_{60}$):** Law Enforcement Agency (LEA) Hard Statutory Resolution Cap.
   * Dynamic progress bar with automatic overdue highlighting and status badge.
   * **Interactive Clock Simulation Slider:** Enables demonstration of time progression (Days 0 to 75), triggering real-time transitions from `WITHIN_CUSTOMER_WINDOW` $\to$ `WITHIN_BANK_WINDOW` $\to$ `WITHIN_LEA_WINDOW` $\to$ `EXPIRED_UNRESOLVED`.
3. **Multilingual Customer Advisory Letter (EN / BN / HI):**
   * Live vernacular toggle rendering deterministic customer letters in English, Bengali (বাংলা), and Hindi (हिन्दी).
   * Web-safe Unicode font fallback stack (`'Noto Sans Bengali'`, `'Bangla MN'`, `'Noto Sans Devanagari'`, `'Mangal'`) ensuring crisp typography on all systems.
   * Prominent **Mandatory Legal Disclaimer** for Bengali and Hindi drafts indicating they are research prototypes requiring certified native-speaker and legal counsel review prior to live dispatch.
4. **Regulatory Export Desk:**
   * **Customer Notice (.txt):** Plain text advisory document with notice ID and reason codes.
   * **Customer Notice (.html):** Fully styled HTML letter with embedded web-safe Unicode font fallbacks.
   * **FIU-IND STR (JSON):** Synthetic Suspicious Transaction Report JSON structure.
   * **NCRP Incident (JSON):** Synthetic National Cybercrime Reporting Portal incident payload.
   * All regulatory exports are watermarked with `"SYNTHETIC - NOT FOR FILING"`.
5. **Grievance & Disagreement Cryptographic Audit Ledger:**
   * Live SHA-256 hash-chain verification badge (`✅ CRYPTOGRAPHIC HASH CHAIN VERIFIED`).
   * Audit log viewer displaying logged customer grievances and officer disagreements.
   * Interactive submission form enabling officers to log customer dispute statements and evidence, immediately computing `SHA256(prev_hash || canonical_payload)` and appending to the ledger.

---

## 5. View 4: Evaluation, Sensitivity Testing & Governance Laboratory

View 4 provides evaluators, data scientists, and regulatory auditors with empirical, reproducible evidence across PRD Pillars 1, 2, and 3 under **FR-7** and **FAT\* governance standards**.

### Key Components
1. **Interactive Risk Band Threshold Controls:**
   * Dynamic sliders for Priority Alert ($p \ge 0.85$) and Additional Review ($p \ge 0.35$).
   * Live recomputation of Precision, Recall, F1, alert counts, and percentage of the test split.
   * Automated **Threshold Inversion Warning** if Priority cutoff is set below Review cutoff.
2. **Probabilistic Calibration & Reliability Diagram:**
   * Expected Calibration Error (ECE) metric cards comparing Uncalibrated (7.87%), Platt Scaling (0.22% / 1.53%), and Isotonic Regression (0.52%) against the proposed regulatory 5.0% threshold.
   * Calibration bin comparison table detailing sample counts, mean predicted confidence, observed positive rates, and calibration gaps.
   * Architectural decision rationale (ADR-011) documenting why Platt scaling was selected to maintain smooth ranking for borderline cases.
3. **Merchant Size Tier Breakdown & Durga Puja Stress Test:**
   * Enterprise tier breakdown (Tier 1 Micro-Kirana, Tier 2 Medium Retail, Tier 3 Wholesale) validating 0.0% false alert rates.
   * Festive transaction volume surge multiplier slider (1.0x to 15.0x) demonstrating that because festival merchants accumulate retail revenue ($V_p = 0.0$) and maintain repeat customer stability ($M_{\text{local}} \ge 0.50$ with $w_{M_{\text{local}}} < 0$), false priority alerts remain strictly 0 even at 15x commercial load.
4. **Pillar 3 & 4 Cryptographic and CPU Benchmarks:**
   * **HMAC Key-Rotation Sliding Overlap:** Evaluates 0h, 6h, 12h, and 24h configurations proving 0.0% string collision and forward secrecy.
   * **PSI vs HMAC Comparative Lab:** Empirical benchmarks showing HMAC-SHA256 is 3,500x to 6,400x faster and 6x smaller than DH-PSI.
   * **CPU Hardware Latency Percentiles:** Graph edge ingestion throughput (~235,000 edges/s), query latency ($p_{50}=0.131\text{ms}, p_{95}=0.160\text{ms}, p_{99}=0.187\text{ms}$), scoring latency, and emergency revocation latency ($p_{95}=0.683\text{ms}$).
5. **Full Evaluation Orchestrator & Governance Guardrails:**
   * "Run Full Evaluation Suite" button executing `eval/run_all.py` across all 3 pillars with progress spinner.
   * Constitutional guardrails box detailing Advisory-Only invariants, Synthetic-Only data, Demographic Attribute Exclusion, and Human-in-the-Loop decision rights with direct links to `docs/model_card.md` and `docs/privacy_notes.md`.

---

## 6. Human Screenshot Capture Checklist

For demonstration reports, hackathon submission slides, and audit dossiers, capture the following standard high-resolution screenshots from `http://localhost:8501`:

### View 1: Privacy Boundary Inspector
- [ ] **Screenshot 01 — Top Advisory Banner & System Telemetry Sidebar**
  * *View:* View 1.
  * *Elements to show:* The persistent amber top banner (`⚠️ ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions.`), sidebar with Run ID (`RUN-CHAKRA-202611-SIM-DEV`), Model Version (`1.0.0`), Feature Engine (`feature_v1_graph_2hop`), and Simulated feed freshness indicator.
  * *File Name Suggestion:* `docs/screenshots/01_banner_and_sidebar.png`

- [ ] **Screenshot 02 — Konnagar ₹5,00,000 Scam Dual-Pane Boundary Inspection**
  * *View:* View 1 with `🚨 Konnagar ₹5,00,000 Scam (Case SYN-0042)` selected.
  * *Elements to show:* Side-by-side comparison. Left pane showing raw accounts (`ACC_BANK_A_000042`, `Synth_Rohit_De`, `₹5,00,000.00`). Right pane showing 64-char HMAC tokens (`c3ab84...`) and log amounts (`13.1224`).
  * *File Name Suggestion:* `docs/screenshots/02_konnagar_dual_pane_boundary.png`

- [ ] **Screenshot 03 — Mock HSM Allowed / Blocked Boundary Policy Table**
  * *View:* View 1, scrolled down to the dark navy header `🔒 Mock HSM (simulated, not certified) CRYPTOGRAPHIC ZERO-PII BOUNDARY SPECIFICATION`.
  * *Elements to show:* Complete 8-row governance table showing Account Number (Blocked & Tokenized), Customer Name (Blocked), Balance (Blocked), Amount (Transformed log compression), and $\Delta t$ (Transformed relative delay).
  * *File Name Suggestion:* `docs/screenshots/03_boundary_policy_table.png`

- [ ] **Screenshot 04 — Real-Time Zero-PII Leakage Audit Verification**
  * *View:* View 1, after clicking `🔍 Run Live Zero-PII Leakage Audit`.
  * *Elements to show:* Green banner (`✅ ZERO-PII INTEGRITY VERIFIED (PASS)`), and the 5 metric cards: 5/5 Banks Audited, 5,005 Accounts, 0 Account Leaks, 0 Name Leaks, and latency (~700ms).
  * *File Name Suggestion:* `docs/screenshots/04_live_pii_audit_passed.png`

- [ ] **Screenshot 05 — Ephemeral Key Rotation & 24h Overlap Bridge Inspector**
  * *View:* View 1 with `🔄 Ephemeral Key Rotation & Overlap Inspector` toggled ON.
  * *Elements to show:* Epoch 1 Token vs Epoch 2 Token comparison, 0.0% String Collision metric, Active 24h Overlap metric, and 0.0% Post-Window Linkability.
  * *File Name Suggestion:* `docs/screenshots/05_key_rotation_overlap_demo.png`

- [ ] **Screenshot 06 — Durga Puja Kirana Festival Surge (Hard Negative)**
  * *View:* View 1 with `🎪 Durga Puja Festival Surge (Kirana Hard Negative)` selected.
  * *Elements to show:* Left pane showing Kolkata retail transactions (`₹1,200` to `₹8,500`), green badge `BENIGN RETAIL SURGE (HARD NEGATIVE)`, and governance note on 0.0% false alert rate in Priority band.
  * *File Name Suggestion:* `docs/screenshots/06_durga_puja_hard_negative.png`

- [ ] **Screenshot 07 — Unjoined Bank Exit (Institutional Blind-Spot Analysis)**
  * *View:* View 1 with `👁️‍🗨️ Unjoined Bank Exit (Bank D / Bank E Blind Spot)` selected.
  * *Elements to show:* Raw transactions exiting to Bank E, right pane showing `[BLOCKED: UNJOINED BANK_E]`, and provenance note on partial visibility warnings.
  * *File Name Suggestion:* `docs/screenshots/07_unjoined_bank_blind_spot.png`

### View 2: Nodal Officer War-Room Desk
- [ ] **Screenshot 08 — Case SYN-0042 Dossier, Score & Risk Band Status Label**
  * *View:* View 2 (`2. ⚖️ Nodal Officer War-Room Desk`).
  * *Elements to show:* Case ID `SYN-0042`, Priority tier badge with score `0.9892`, `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` status label pill, and partial visibility warning (2/5 banks).
  * *File Name Suggestion:* `docs/screenshots/08_case_syn0042_dossier.png`

- [ ] **Screenshot 09 — Signed Feature Contributions & Demographic Blocklist**
  * *View:* View 2, middle section.
  * *Elements to show:* Feature contribution metrics ($V_p, Z_{\text{dormancy}}, M_{\text{local}}, H_{\text{out}}$), protective negative weight on merchant stability, reason codes, and demographic blocklist verification banner.
  * *File Name Suggestion:* `docs/screenshots/09_signed_feature_contributions.png`

- [ ] **Screenshot 10 — Surgical Proportionality Calculator & Over-Restriction Warning**
  * *View:* View 2, lower section.
  * *Elements to show:* Proportionality calculator metrics (₹85,000 Unrestricted vs ₹2,500 Lien), 2.86% affected ratio, legacy freeze contrast (₹87,500), dynamic warning alerts, and constitutional safeguard directive note.
  * *File Name Suggestion:* `docs/screenshots/10_proportionality_calculator.png`

### View 3: Vernacular Notice & Statutory SLA Desk
- [ ] **Screenshot 11 — Multilingual Customer Letter in Bengali (বাংলা)**
  * *View:* View 3 (`3. 📜 Vernacular Notice & RBI SLA Desk`) with Bengali toggle selected.
  * *Elements to show:* Bengali advisory text rendering natively with Unicode fonts, legal disclaimer banner, and Case ID `SYN-0042`.
  * *File Name Suggestion:* `docs/screenshots/11_vernacular_notice_bengali.png`

- [ ] **Screenshot 12 — Multilingual Customer Letter in Hindi (हिन्दी)**
  * *View:* View 3 with Hindi toggle selected.
  * *Elements to show:* Devanagari advisory text, proportional lien breakdown (₹85,00, balance vs ₹2,500 lien), and statutory dispute rights.
  * *File Name Suggestion:* `docs/screenshots/12_vernacular_notice_hindi.png`

- [ ] **Screenshot 13 — Statutory 60-Day SLA Timeline Tracker (Day 0 Active)**
  * *View:* View 3, Section 2 at Day 0.
  * *Elements to show:* Green status card `🟢 STAGE 1: WITHIN CUSTOMER WINDOW (Days 0–20)`, 20 days remaining metric, milestone progress bar, and simulation slider at 0.
  * *File Name Suggestion:* `docs/screenshots/13_sla_timeline_stage1.png`

- [ ] **Screenshot 14 — Fast-Forward Clock Simulation (Overdue Stage 4 Alert)**
  * *View:* View 3, Section 2 with simulation slider moved to Day 65.
  * *Elements to show:* Red status alert `🔴 STAGE 4: STATUTORY HARD CAP EXPIRED (>60 Days)`, Overdue counter, and directive to lift provisional lien (reference - needs legal review: RBI Annex III).
  * *File Name Suggestion:* `docs/screenshots/14_sla_timeline_stage4_expired.png`

- [ ] **Screenshot 15 — Regulatory Export Buttons & Cryptographic Grievance Chain**
  * *View:* View 3, Sections 4 & 5.
  * *Elements to show:* Download buttons with "SYNTHETIC - NOT FOR FILING" badges, Green hash chain verification banner (`✅ CRYPTOGRAPHIC HASH CHAIN VERIFIED`), and grievance ledger table.
  * *File Name Suggestion:* `docs/screenshots/15_exports_and_grievance_ledger.png`

### View 4: Evaluation & Governance Laboratory
- [ ] **Screenshot 16 — Interactive Threshold Sliders & Live Alert Recomputation**
  * *View:* View 4 (`4. 🧪 Evaluation & Governance Laboratory`).
  * *Elements to show:* Sliders for Priority Alert ($p \ge 0.85$) and Additional Review ($p \ge 0.35$), live recomputation metrics (Priority volume, 100.0% precision, 85.3% safe accounts).
  * *File Name Suggestion:* `docs/screenshots/16_interactive_thresholds.png`

- [ ] **Screenshot 17 — Probabilistic Calibration Reliability Diagram & ECE Display**
  * *View:* View 4, Section 2.
  * *Elements to show:* ECE metric cards (Platt 0.22% vs Uncalibrated 7.87%), calibration bin table comparing predicted confidence vs observed true positive fraction.
  * *File Name Suggestion:* `docs/screenshots/17_calibration_ece_table.png`

- [ ] **Screenshot 18 — Durga Puja Festival Surge Stress Test (15x Volume Multiplier)**
  * *View:* View 4, Section 3 with surge multiplier slider at 15.0x.
  * *Elements to show:* Merchant tier breakdown table (0.0% false alert rate across all tiers), 15x slider metric card showing 0 / 433 false priority alerts, and empirical stress curve table.
  * *File Name Suggestion:* `docs/screenshots/18_durga_puja_stress_test_15x.png`

- [ ] **Screenshot 19 — Cryptographic PSI vs HMAC Benchmark & CPU Latency Percentiles**
  * *View:* View 4, Section 4.
  * *Elements to show:* HMAC vs DH-PSI benchmark table (3,500x to 6,400x speedup), HMAC key-rotation overlap trade-off table, and CPU percentiles (p50=0.131ms, p95=0.160ms, p99=0.187ms query latency).
  * *File Name Suggestion:* `docs/screenshots/19_psi_vs_hmac_cpu_benchmarks.png`

- [ ] **Screenshot 20 — Constitutional Governance Guardrails & Evaluation Orchestrator**
  * *View:* View 4, Section 5.
  * *Elements to show:* 'Run Full Evaluation Suite' button, constitutional guardrails box (advisory-only, synthetic-only, zero protected attributes, human-in-the-loop), and links to `model_card.md` and `privacy_notes.md`.
  * *File Name Suggestion:* `docs/screenshots/20_governance_guardrails.png`

---

## 7. Visual Checklist & Layout Integrity Standards

To ensure clean enterprise presentation across different screen widths (1024px, 1280px, 1440px) and zoom levels (100%, 125%):

1. **Page Starts at Top on View Switch:** Main view container automatically resets scroll offset to 0 (`scrollTo({top: 0})`) when switching consoles via the sidebar radio router. The advisory banner, prototype tag, breadcrumbs, and page title are immediately and fully visible.
2. **Advisory Banner Fully Visible:** Top persistent statutory banner (`⚠️ ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions`) and the prototype tag (`Synthetic data prototype / not an official system`) must be completely unobscured with no vertical clipping at the top.
3. **No Clipped Cards or Badges:** Archetype Classification and Telemetry cards use fluid flexbox layouts (`min-height: 72px`) without rigid overflow constraints; multi-line badges (e.g. `CRITICAL ILLICIT MULE RING`) wrap cleanly without truncating text or bottom borders.
4. **Fixed-Layout HTML Tables Without Horizontal Scroll:** Dual-Pane Cross-Boundary inspection and topology tables render via `render_html_table()` with fixed layout (`table-layout: fixed; width: 100%`), explicit percentage column widths, right-aligned numeric headers/cells, left-aligned text, tabular numerals (`font-variant-numeric: tabular-nums`), full values in HTML `title` attributes on hover (zero data truncation), and complete records in expander panels. All columns are simultaneously visible at 1024px, 1280px, and 1440px without any horizontal scrollbar.
5. **Identical Vertical Alignment in Paired Panes:** Paired dual-pane containers (Bank-Local vs Central Relay) share identical header container heights (fixed 52px), identical one-line legal disclaimers, symmetric card padding, and aligned row tops and bottoms.
6. **Bottom Box Visibility:** Explanatory callouts, statutory notes, and compliance disclaimers near the bottom of views (e.g. PRD Section 2.2 / NFR Protected Attributes box) remain fully visible with generous bottom clearance (~3.5rem) and zero clipping.
7. **Signed Feature Arrow & Label Fidelity:** Feature contribution deltas follow mathematical sign truth:
   - Positive contribution ($C_i > 0$): increases risk $\rightarrow$ positive delta ($+C_i$), up arrow, risk color (`normal`), honest label (e.g. `Raises risk`).
   - Negative contribution ($C_i < 0$): decreases risk $\rightarrow$ negative delta ($-C_i$), down arrow, protective color (`inverse`), label `(Protective)`.
   - Zero contribution ($C_i = 0$): neutral $\rightarrow$ zero delta, neutral color (`off`), label `(Neutral)` or supporting note.

---

## 8. How to Launch & Verify

```bash
# 1. Run UI in standalone mode (single command)
streamlit run ui/app.py

# 2. Or run via Makefile target
make run-ui

# 3. Execute automated UI smoke test suite
pytest tests/test_ui_smoke.py -v
```
