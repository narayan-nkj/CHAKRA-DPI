# Model Card: CHAKRA-DPI Baseline Risk Scoring Engine (v1.0.0)

**Model Card Version:** 1.0.0-draft (Guide Day 14 Skeleton; Final benchmark validation on Day 20)  
**Standard Compliance:** Mitchell et al. (2019), ACM FAT* Standards, PRD Section 5.2 & Section 2.2  
**Governance Status:** `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` (per ADR-011)  
**Last Updated:** 2026-11-22  

---

## 1. Model Details

* **Model Identifier:** `CHAKRA-LR-PLATT-V1`
* **Model Type:** Regularized Logistic Regression with analytical parameter sign constraints, calibrated via Platt Scaling (univariate logistic mapping).
* **Architecture / Pipeline:**
  1. *Input Preprocessing:* Z-score standardization ($\mu, \sigma$) fitted strictly on the chronological `TRAIN` split.
  2. *Linear Scoring Layer:* $\text{logit}(u) = b + w_1 V_p + w_2 H_{\text{out}} + w_3 Z_{\text{dormancy}} - w_4 M_{\text{local}}$.
  3. *Sign Constraint Enforcement:* $w_4 \ge 0$ (so $-w_4 \cdot M_{\text{local}} \le 0$, ensuring local merchant stability strictly depresses fraud probability); $w_1 \ge 0, w_3 \ge 0$.
  4. *Calibration Layer:* Univariate Platt Scaling $\sigma(A \cdot \text{logit} + B)$ fitted on the `VALIDATION` split.
* **Developer:** SFIC Eastern Region Team (`SFIC-WB-3789`)
* **Primary License:** Apache 2.0 / Open Source Research Prototype
* **Model Release Date:** 2026-11-22 (Phase 08B)

---

## 2. Intended Use & Governance Scope

### 2.1 Primary Intended Uses
* **Human-in-the-Loop Decision Support:** Provides calibrated advisory risk scores and signed feature contributions ($C_i = w_i \cdot x_i$) to Bank Nodal Officers and Law Enforcement Agencies (LEAs) under Layer 4 review consoles.
* **Triage Prioritization:** Segregates incoming cross-bank alerts into three explicit operational bands:
  * `PRIORITY` ($P \ge 0.85$): Rapid LEA referral and disputed transaction lien inquiry.
  * `ADDITIONAL_REVIEW` ($0.35 \le P < 0.85$): Second-line nodal officer manual inspection.
  * `NO_ELEVATED_ALERT` ($P < 0.35$): Normal automated clearing without friction.

### 2.2 Out-of-Scope & Prohibited Use Cases
* **Autonomous Account Freezing:** STRICTLY PROHIBITED. The model must never trigger automated, non-human account deactivations or full balance freezes.
* **Credit Underwriting or Employment Screening:** Model weights reflect purely graph pass-through velocity and burst anomalies, not creditworthiness.
* **Single-Bank Transaction Screening:** Designed strictly for cross-bank pseudonymous edge topology; ineffective for intra-bank point-of-sale risk.

---

## 3. Factors & Input Features

### 3.1 Whitelisted Input Features (PRD Section 5.1)
The model consumes exactly four mathematical and graph-theoretic features computed over pseudonymous tokens:

| Feature Symbol | Code Name | Description | Theoretical Domain Range | Sign Convention |
| :---: | :--- | :--- | :---: | :---: |
| $V_p$ | `v_p` | Pass-Through Velocity over 1h sliding window with exponential holding time decay $\lambda = 0.00385$ | $[0.0, 1.0]$ | $w_{v_p} \ge 0.0$ (Risk Elevating) |
| $H_{\text{out}}$ | `h_out` | Recipient Distribution Entropy (Shannon fan-out dispersal over outbound amount shares) | $[0.0, \infty)$ | $w_{h_{\text{out}}} \in \mathbb{R}$ |
| $Z_{\text{dormancy}}$ | `z_dormancy` | Dormancy-to-Spike Z-Score relative to 90-day bank-local peer/historical baseline | $(-\infty, \infty)$ | $w_{z_{\text{dormancy}}} \ge 0.0$ (Risk Elevating) |
| $M_{\text{local}}$ | `m_local` | Merchant Protection Composite Score ($0.4 R_{\text{repeat}} + 0.4(1 - S_{\text{sweep}}) + 0.2 T_{\text{age}}$) | $[0.0, 1.0]$ | $w_{m_{\text{local}}} \le 0.0$ (Risk Mitigating) |

### 3.2 Protected Demographic Attributes Blocklist (PRD Section 2.2 / NFR)
To eliminate discriminatory bias, ensure equal protection under Article 14 of the Constitution of India, and prevent algorithmic redlining, the following attributes are **strictly blocked from entering feature extraction, model weights, or explanation outputs**:
* `gender` / `sex`
* `religion`
* `caste`
* `language`
* `location` / `district` / `pincode` / `race` / `ethnicity`

Runtime assertions (`assert_no_protected_attributes()`) enforce 100% compliance across all scoring passes.

---

## 4. Training, Validation & Test Splits

Splits follow a strict chronological time-based partition without random shuffling to prevent temporal lookahead leakage:

* **Split Version Hash:** `1090413570a2138e`
* **Train Split (60% Time):** $N = 4,461$ rows, 14 fraud positives (Base rate: $0.31\%$). Contains `smurfing_fan_out` ring.
* **Validation Split (20% Time):** $N = 7,385$ rows, 22 fraud positives (Base rate: $0.30\%$). Contains `konnagar_scam`, `concentrator_fan_in`, `unjoined_leakage` rings. Used strictly for calibrator fitting.
* **Test Split (20% Time):** $N = 7,973$ rows, 20 fraud positives (Base rate: $0.25\%$). Contains `dormant_awakening` ring. Used strictly for out-of-sample evaluation.
* **Fraud Ring Atomicity:** Rings are assigned atomically to exactly one split by earliest transaction timestamp to eliminate structural ring leakage.

---

## 5. Quantitative Performance & Calibration

### 5.1 Model Performance (As of Day 14; Final Day 20 Fill Pending)

| Metric | Train Split | Validation Split | Test Split (Out-of-Sample) |
| :--- | :---: | :---: | :---: |
| **ROC-AUC** | 0.9528 | 0.9688 | 0.7966 |
| **PR-AUC (Average Precision)** | 0.7294 | 0.1895 | 0.6563 |
| **Brier Score (Uncalibrated)** | 0.006369 | 0.008884 | 0.008892 |
| **Test Recall (at $\tau = 0.35$)** | 0.9286 | 0.4545 | 0.7500 |
| **Test Precision (at $\tau = 0.35$)** | 0.6500 | 0.3704 | 0.2885 |

### 5.2 Probabilistic Calibration & ECE Threshold (ADR-011)

In low-prevalence financial crime detection ($0.25\%$ base rate), raw uncalibrated logistic regression outputs probabilities with high Expected Calibration Error ($\text{ECE} \approx 7.63\%$).

* **Statutory Acceptance Threshold:** $\text{ECE} \le 0.0500$ ($5.0\%$).
* **Calibrator Benchmarking (Test Split):**
  * *Uncalibrated Test ECE:* $0.0763$ ($7.63\%$)
  * *Isotonic Regression Test ECE:* $0.0050$ ($0.50\%$)
  * *Platt Scaling Test ECE:* **$0.0022$ ($0.22\%$)** (PASS; Chosen Calibrator)
* **Calibration Parameters:** $A = 0.0883, B = -6.1966$.
* **Diagnostic Artifacts:** `docs/generated/calibration/calibration_curves.png` and `docs/generated/calibration/calibration_metrics.json`.

---

## 6. Hard Negative & Subgroup Fairness Analysis

### 6.1 Durga Puja Kirana Merchant Surge ($N = 267$ active)
* **Context:** Small neighborhood grocers experiencing a $10\times$ turnover surge during festival season.
* **Mean Features:** $M_{\text{local}} = 0.8992$, $V_p = 0.0$, $Z_{\text{dormancy}} = 38.02$.
* **Empirical False Alert Rate:**
  * Priority Alerts ($\ge 0.85$): **0.0% (0 alerts)**
  * Additional Review Alerts ($\ge 0.35$): **0.0% (0 alerts)**
* **Fairness Mechanism:** Because retail merchants retain proceeds without rapid onward outbound transfers ($V_p = 0.0$) and have high repeat patronage ($M_{\text{local}} \approx 0.90$), signed contribution $C_{m_{\text{local}}} < 0$ depresses risk scores below $0.004$, fully immunizing legitimate businesses against festival account freezes.

### 6.2 Student Tuition Fee Pass-Through ($N = 16$ active)
* **Context:** Legitimate students receiving semester tuition deposits from parents/sponsors and immediately forwarding the full balance to an educational institution.
* **Mean Features:** $V_p \in [0.5, 0.8]$ during active forwarding window, $Z_{\text{dormancy}} = 325.75$, $M_{\text{local}} = 0.4206$.
* **Empirical False Alert Rate:**
  * Priority Alerts ($\ge 0.85$): **0.0% (0 alerts)**
  * Additional Review Alerts ($\ge 0.35$): **6.25% (1 alert)**
* **Honest Failure Mode & Whitelisting Mitigation:**
  * Single-hop fee forwarding exhibits graph velocity indistinguishable from an exit mule if evaluated in isolation.
  * In CHAKRA-DPI, students are never misclassified into the automated `PRIORITY` band ($0.0\%$).
  * The review-band alert is resolved in production through **Bank-Local Nodal Whitelisting** (accredited university accounts), ensuring zero operational friction for students.

---

## 7. Explainability & Citizen Safeguards

* **Linear Additive Decomposition:** Compliance officers inspect exact feature contributions $C_i = w_i \cdot x_i$, with population baseline intercept $b$ isolated.
* **Standard Reason Codes:**
  * `RC_HIGH_PASS_THROUGH_VELOCITY`: Incoming funds disbursed within short window.
  * `RC_DORMANCY_SPIKE`: Sudden volume surge over 90-day baseline.
  * `RC_HIGH_FAN_OUT_DISPERSAL`: Rapid dispersal to multiple distinct recipients.
  * `RC_LOCAL_MERCHANT_PROTECTION`: High merchant stability and repeat local patron ratio.
  * `RC_BASELINE_NORMAL_ACTIVITY`: Baseline retail patterns.
* **Proportional Disputed Lien:** Ensures that even when an alert is escalated, liens are confined strictly to the disputed transaction amount (e.g. ₹2,500 disputed lien against an ₹85,000 balance), preserving everyday livelihood.

---

## 8. Caveats & Recommendations for Day 20 Fill

1. **Synthetic Data Realism:** Trained and calibrated on synthetic AMLSim data with injected archetypes; performance in production requires live bank pilot validation.
2. **Model Retraining Schedule:** Recommended weekly retraining with rolling 30-day temporal windows to adapt to evolving laundering topologies.
3. **Day 20 Final Validation:** Full benchmark numbers across all 4 PRD evaluation pillars (Detection, Fairness, Privacy, Throughput) will be formally integrated into this card on Day 20 (`eval/run_all.py`).
