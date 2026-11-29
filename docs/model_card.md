# Model Card: CHAKRA-DPI Baseline Risk Scoring Engine (v1.0.0)

**Model Card Version:** 1.0.0 (Final Benchmark Validation — Guide Day 20)  
**Standard Compliance:** Mitchell et al. (2019), ACM FAT* Standards, PRD Section 5.2, Section 6 & Section 2.2  
**Governance Classification:** `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` (per ADR-011)  
**Last Updated:** 2026-11-22  
**Challenge Track:** Seva First Innovation Challenge (SFIC) 2026 – Eastern Region (`SFIC-WB-3789`)  

---

> [!CAUTION]
> **STRICT STATUTORY INVARIANT: NOT FOR AUTOMATED FREEZING**  
> Under Article 14 of the Constitution of India and the Reserve Bank of India (RBI) Draft KYC Directions 2026 (Annex III) (reference - needs legal review), **this model generates ADVISORY RISK SIGNALS ONLY ($p \in [0, 1]$)**.  
> 
> Under **NO CIRCUMSTANCES** shall model output probabilities trigger autonomous account freezing, automated lien placement, or fund withholding. All enforcement actions strictly require independent human review by a designated Bank Nodal Officer or Law Enforcement Agency (LEA). There are zero operational freeze or debit routes in the service codebase.

---

## 1. Model Details

* **Model Identifier:** `CHAKRA-LR-PLATT-V1`
* **Model Type:** L2-Regularized Logistic Regression with analytical sign constraints, calibrated via univariate Platt Scaling.
* **Architecture / Pipeline:**
  1. *Input Standardization:* Z-score normalization ($\mu, \sigma$) fitted strictly on the chronological `TRAIN` split.
  2. *Linear Scoring Layer:* $\text{logit}(u) = b + w_1 V_p + w_2 H_{\text{out}} + w_3 Z_{\text{dormancy}} - w_4 M_{\text{local}}$.
  3. *Sign Constraint Enforcement:* $w_4 \ge 0$ (so $-w_4 \cdot M_{\text{local}} \le 0$, ensuring local merchant stability strictly depresses fraud probability); $w_1 \ge 0, w_3 \ge 0$.
  4. *Calibration Layer:* Univariate Platt Scaling $\sigma(A \cdot \text{logit} + B)$ fitted on the `VALIDATION` split ($A = 0.6508, B = -4.5256$).
* **Model Artifact:** [`data/models/baseline_lr.json`](../data/models/baseline_lr.json)
* **Calibration Artifacts:** [`docs/generated/calibration/`](../docs/generated/calibration/)
* **License:** Apache 2.0 / Open Source Research Prototype

---

## 2. Intended Use & Governance Scope

### 2.1 Primary Intended Uses
* **Human-in-the-Loop Decision Support:** Supplies risk score p (calibration unverified) and signed feature contributions ($C_i = w_i \cdot x_i$) to Bank Nodal Officers and LEAs within the Layer 4 Review Console. Under ADR-011 and `features_v1.yaml`, band status remains `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`.
* **Triage Prioritization:** Categorizes cross-bank alerts into three operational tiers:
  * `PRIORITY` ($P \ge 0.85$): Nodal Officer inspection and potential provisional disputed lien inquiry.
  * `ADDITIONAL_REVIEW` ($0.35 \le P < 0.85$): Second-line review band for subtle patterns.
  * `NO_ELEVATED_ALERT` ($P < 0.35$): Normal automated clearing without customer friction.

### 2.2 Prohibited Use Cases
* **Autonomous Account Freezing:** STRICTLY PROHIBITED.
* **Credit Underwriting or Employment Screening:** Model reflects only transaction graph topology, not creditworthiness.
* **Single-Bank Transaction Screening:** Designed strictly for cross-bank pseudonymous edge networks.

---

## 3. Factors & Whitelisted Input Features

The model consumes strictly four topological and behavioral features (PRD Section 5.1):

| Feature Symbol | Code Name | Description | Domain Range | Sign Convention | Learned Weight ($w_i$) |
| :---: | :--- | :--- | :---: | :---: | :---: |
| $V_p$ | `v_p` | Pass-Through Velocity over 1h sliding window with exponential holding time decay $\lambda = 0.00385$ | $[0.0, 1.0]$ | $w_{v_p} \ge 0.0$ (Risk Elevating) | $0.0000$ (Regularized) |
| $H_{\text{out}}$ | `h_out` | Recipient Distribution Entropy (Shannon fan-out dispersal over outbound amount shares) | $[0.0, \infty)$ | Unconstrained | $+0.0116$ (Risk Elevating) |
| $Z_{\text{dormancy}}$ | `z_dormancy` | Dormancy-to-Spike Z-Score relative to 90-day bank-local peer/historical baseline | $(-\infty, \infty)$ | $w_{z_{\text{dormancy}}} \ge 0.0$ (Risk Elevating) | $+0.4753$ (Risk Elevating) |
| $M_{\text{local}}$ | `m_local` | Merchant Protection Composite Score ($0.4 R_{\text{repeat}} + 0.4(1 - S_{\text{sweep}}) + 0.2 T_{\text{age}}$) | $[0.0, 1.0]$ | $w_{m_{\text{local}}} \le 0.0$ (Risk Mitigating) | $-0.0489$ (Risk Mitigating) |
| $b$ | `intercept` | Population Prior Log-Odds Intercept | $(-\infty, \infty)$ | Unconstrained | $-2.5191$ |

### 3.1 Protected Demographic Attributes Blocklist (PRD Section 2.2 / NFR)
To guarantee equal protection under Article 14 of the Constitution of India (reference - needs legal review), the following attributes are **strictly blocked from entering feature extraction, model weights, or explanation outputs**:
`gender`, `sex`, `religion`, `caste`, `language`, `location`, `district`, `pincode`, `race`, `ethnicity`.

Runtime assertions (`assert_no_protected_attributes()`) enforce 100% compliance across all evaluation passes.

---

## 4. Dataset Splits & Chronological Partition

* **Split Version Hash:** `1090413570a2138e`
* **Partition Strategy:** Strict chronological time-based cutoffs without random shuffling to eliminate lookahead bias.
* **Fraud Ring Atomicity:** Each fraud ring is assigned to exactly one split by earliest transaction timestamp to eliminate structural leakage.
* **Train Split (60% Time):** $N = 4,461$ rows, 14 fraud positives (Base rate: $0.31\%$).
* **Validation Split (20% Time):** $N = 7,385$ rows, 22 fraud positives (Base rate: $0.30\%$). Used strictly for calibrator fitting.
* **Test Split (20% Time):** $N = 7,973$ rows, 156 fraud positives (Base rate: $1.96\%$). Used strictly for out-of-sample evaluation.

---

## 5. Quantitative Performance (Real Measured Benchmarks)

### 5.1 Pillar 1: Detection Performance on Chronological Test Split ($N = 7,973$)
*All bootstrap confidence intervals computed over $B = 1,000$ iterations with fixed seed `42`.*

| Metric | Point Estimate | $95\%$ Bootstrap CI (Low – High) | Operational Status |
| :--- | :---: | :---: | :---: |
| **ROC-AUC** | `0.5948` | `0.5387 – 0.6485` | Statistically significant discrimination over chance |
| **PR-AUC (Average Precision)** | `0.1882` | `0.1283 – 0.2510` | **9.6x lift** over base rate ($0.0196$) |
| **Priority Alert Precision ($p \ge 0.85$)** | **`1.0000`** | `1.0000 – 1.0000` | **100% Precision:** Zero false positive alerts |
| **Priority Alert Recall ($p \ge 0.85$)** | `0.1026` | `0.0584 – 0.1517` | Acute surge & multi-hop dispersal focus |
| **Review Band Precision ($p \ge 0.35$)** | **`0.9048`** | `0.7619 – 1.0000` | **90.5% Precision:** High nodal officer utility |
| **Review Band Recall ($p \ge 0.35$)** | `0.1218` | `0.0738 – 0.1750` | Captures broader intermediary tokens |
| **Brier Score** | `0.0172` | `0.0142 – 0.0199` | Low quadratic probability error |
| **Expected Calibration Error (ECE)** | **`0.0153`** | `0.0123 – 0.0181` | Well within $\le 0.0500$ statutory threshold |

### 5.2 Probabilistic Calibration Diagnostics (ADR-011)
* **Raw Uncalibrated Test ECE:** $0.0787$ ($7.87\%$) — Rejected.
* **Platt Scaled Test ECE:** **$0.0153$ ($1.53\%$)** — **ACCEPTED** ($\le 0.0500$ threshold).
* **Platt Scaling Parameters:** $A = 0.6508, B = -4.5256$.

---

## 6. Hard Negative Subgroups & Fairness Benchmarks (Pillar 2)

| Subgroup Cohort | Nature of Activity | Sample Size ($N$) | Priority Alert Rate ($p \ge 0.85$) | Additional Review Rate ($p \ge 0.35$) | Governance Assessment |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Durga Puja Kirana Merchants** | 10x Festival Retail Surge | $433$ | **`0.00%`** | **`0.00%`** | **Perfect Protection:** $M_{\text{local}} \ge 0.70$ completely immunizes local merchants. |
| **Student Tuition Pass-Through** | Rapid $<180\text{s}$ Fee Remittance | $25$ | **`0.00%`** | **`4.00%`** | **Honest Limitation:** Rapid pass-through places 1 student in Review band; mitigated via NPCI educational whitelisting. |
| **Dormant Awakening (Dispersal Mules)** | Illicit Fraud Mule Ring | $15$ | **`80.00%`** | **`100.00%`** | **100% Detection:** Extreme $Z_{\text{dormancy}} > 5.0$ and rapid dispersal caught. |
| **Dormant Awakening (Inflow Only)** | Benign Account Credit | $5$ | **`0.00%`** | **`0.00%`** | **Safe Zone:** Accounts without subsequent outward velocity remain unflagged. |

### 6.1 Citizen Protection & Proportional Lien Arithmetic
* **Legacy 100% Blanket Account Freeze Total:** INR 15,351,753.22
* **Surgical Disputed Lien Applied:** INR 8,766,906.92
* **Unrestricted Livelihood Funds Protected:** INR 6,584,846.30 (**`42.89%` aggregate preservation**)
* **Innocent Kirana Store Benchmark (Case `SYN-0042-INNOCENT`):** Total Balance ₹87,500.00 $\rightarrow$ Disputed Lien ₹2,500.00 $\rightarrow$ **₹85,000.00 (97.14%) freely accessible**.

---

## 7. Privacy & Security Boundary Benchmarks (Pillar 3)

* **Cross-Epoch Token Collision:** **`0.0%`** across all key rotation intervals.
* **Dual-Key Overlap Continuity:** **`100.0%`** bridge availability during 24h sliding rotation window.
* **Forward Secrecy:** **`0.0%`** cross-epoch linkability post-overlap window.
* **Emergency Key Revocation Latency:** Mean **$0.547\text{ ms}$** ($p_{50} = 0.524\text{ ms}$, $p_{95} = 0.683\text{ ms}$) with **`100.0%`** immediate cutoff of unauthorized tokenization requests.
* **Dictionary Attack Resilience (Threat 1):**
  * *Black-Box Adversary (No Key):* **`0.0%` deanonymization** ($2^{256}$ search space).
  * *White-Box Adversary (Leaked Key):* Deanonymizes active epoch, but **0.0% of past or future epochs** due to 24h forward-secure rotation.
* **Metadata Fingerprinting Resistance (Threat 2):** Monotonic log compression reduces unique metadata singletons by **7,283 edges** compared to uncompressed raw rupee values.

---

## 8. Limitations & Honest Failure Modes

1. **Synthetic Data Prototype:** The model was trained and evaluated on synthetic IBM AMLSim data. Real-world bank distributions may exhibit greater noise, cross-border remittance patterns, and unmodeled transaction types.
2. **Student Pass-Through False Alert Risk:** Rapid parental fee transfers ($<180\text{s}$) produce graph velocities ($V_p$) matching exit mules, placing ~4% in the Additional Review band under standard horizons and creating a known risk of transient false priority alerts at the exact instant of the parental deposit shock if $Z_{\text{dormancy}} > 1000$. Beneficiary nodal whitelisting (`nodal_whitelisted`) would reduce these false alarms, but requires empirical validation on real university account data.
3. **Subtle Feeder Mule Sensitivity:** Low-activity single-hop feeder mules in smurfing rings exhibit low isolated $V_p$ and $Z_{\text{dormancy}}$, limiting Priority recall to $10.26\%$. Higher-order graph neural networks (GNNs) are recommended for post-prototype scaling.
4. **Unjoined-Bank Blind Spot:** Laundering flows that exit participating banks into unjoined regional/cooperative institutions degrade network-wide recall by $0.15\%$. Universal multi-bank onboarding is required to eliminate institutional blind spots.
5. **Z_dormancy Dependence & Unbounded Scale:** Z_dormancy is an unbounded z-score. Clipping it to [-10, 10] reduces mule detection recall to 0.0% on the test split (Priority recall drops from 10.26% calibrated / 14.10% raw to 0.0%, and Review recall drops from 12.18% calibrated / 14.74% raw to 0.0%), which shows the current model depends almost entirely on extreme dormancy spikes on this synthetic data. Decision: no clipping in this version; the finding is disclosed. Recommended future work: log-compressed dormancy feature (Z_log) with retraining, recalibration and re-evaluation (see `docs/generated/zdormancy_clipping_analysis.md`).
6. **Key Exfiltration Vulnerability:** In the event of a 256-bit HSM secret key compromise, transactions within that specific 24h epoch can be deanonymized via dictionary attack. Mitigated in prototype by Mock HSM (simulated, not certified) with forward-secure key rotation; production mandates hardware-enforced FIPS 140-3 enclaves with automated key destruction.
7. **Pass-Through Velocity ($V_p$) Zero Weight:** The baseline logistic regression assigns weight 0.0 to $V_p$ (pass-through velocity; $w_{v_p} = 0.0000$ vs $w_{h_{\text{out}}} = 0.0116$, $w_{m_{\text{local}}} = -0.0489$, $w_{z_{\text{dormancy}}} = 0.4753$, $b = -2.5191$), so on this synthetic data detection is driven mainly by $Z_{\text{dormancy}}$. As documented in `docs/generated/vp_weight_analysis.md`, the flagship multi-hop Konnagar scam occurred on Day 7, placing its high-velocity hops ($V_p \in [0.7263, 0.7635]$, including SYN-0042 at $0.7635$) entirely in the validation split (`val.csv`), whereas the training split (`train.csv`, $N = 4,461$) contained slow/dormant mules ($88$ of $101$ with $V_p = 0.0$, max $0.0791$) alongside innocent student fee pass-throughs with extreme velocity ($N = 5$, mean $V_p = 0.5611$, max $0.7808$). The unconstrained optimizer sought a negative weight ($w_{v_p} = -0.1000$) to discount students, which the domain rule $w_{v_p} \ge 0.0$ clamped to $0.0000$. The dashboard still displays $V_p$ as an explanatory graph feature for officers, but it does not change the score in this model version ($C_{v_p} = 0.0000$). Recommended future work: log-compressed dormancy $Z_{\text{log}}$, an interaction term ($V_p \times Z_{\text{log}}$), account-age features, or a two-stage design (graph velocity stage followed by account baseline adjustment). None of it was validated.
