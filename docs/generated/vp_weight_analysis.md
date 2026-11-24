# Pass-Through Velocity ($V_p$) Zero-Weight Root Cause Analysis

> **Status:** Research Investigation & Model Diagnostic Report  
> **Constraint:** Purely diagnostic — zero modifications applied to models, weights, configs, or data splits.  
> **Date:** 2026-11-24  
> **Reference Model:** `RegularizedLogisticRegression` v1.0.0 (`data/models/baseline_lr.json`)  
> **Fitted Weights:** $w_{v_p} = 0.0000, \quad w_{h_{\text{out}}} = 0.0116, \quad w_{m_{\text{local}}} = -0.0489, \quad w_{z_{\text{dormancy}}} = 0.4753, \quad b = -2.5191$

---

## 1. Executive Summary & Root Cause

The trained baseline logistic regression assigns an exact weight of **$w_{v_p} = 0.0$** to Pass-Through Velocity ($V_p$).

### The Primary Cause: Bounded Optimization on an Asymmetric Training Split
1. **$V_p$ is NOT constant or dropped by standardization:**
   In `train.csv`, $V_p$ has 101 non-zero values (up to 0.7808) with mean $0.001903$ and standard deviation $0.025687$. The feature is fully populated and standardized without truncation or zero-variance fallbacks.
2. **The Flagship Multi-Hop Mule Scenario is Absent from Train:**
   The multi-hop Konnagar scam chain occurs on **Day 7 (2026-11-18 14:15–14:18 UTC)**, placing its rapid-layering hops ($V_p = 0.7263$ to $0.7635$) **entirely inside the validation split (`val.csv`)**.
   In the **training split (`train.csv`, Days 1–5)**, the only mule scenarios present are dormant awakening, slow dispersal, and smurfing. Out of 101 mule transactions in `train.csv`:
   - **88 have $V_p = 0.0$** (87.1% zero; background spending or dormant awakening prior to dispersal).
   - Only 13 have $V_p > 0$ (smurfing fan-out hops), with a modest mean $V_p$ of **$0.0592$** (max $0.0791$).
3. **Innocent Hard Negatives Exhibit Extreme Velocity:**
   The training split contains innocent student tuition pass-through accounts (`student_fee_passthrough`, label $= 0$). When students receive tuition funds and immediately pay college fees, their mean $V_p$ is **$0.5611$** (max **$0.7808$**), ten times higher than any mule in the training set.
4. **The Unconstrained Optimizer Demanded a Negative Weight:**
   Because high $V_p$ in `train.csv` is overwhelmingly indicative of **innocent students** rather than mules, an unconstrained logistic regression fits:
   $$w_{v_p} = -0.1000 \quad (\text{or } -0.7764 \text{ with low } \alpha = 0.001)$$
   The unconstrained model attempts to use high velocity as a **protective discount** to prevent false alerts on students.
5. **Domain Sign Enforcement Clamps $w_{v_p}$ to Zero:**
   Per domain logic and PRD Section 5 specifications, `enforce_sign_convention = True` imposes the parameter bound $w_{v_p} \in [0.0, \infty)$ (illicit pass-through velocity must never decrease risk).
   Because the unconstrained loss minimum lies in the negative half-plane ($w_{v_p} < 0$), the L-BFGS-B bounded solver hits the lower bound exactly at **$w_{v_p} = 0.0$**.
6. **Collinearity with $Z_{\text{dormancy}}$ Absorbs Mule Variance:**
   In `train.csv`, $Z_{\text{dormancy}}$ strongly separates mules ($r = 0.3089$ with label; mean z-score $> 1000\sigma$). When $Z_{\text{dormancy}}$ is omitted from the feature set, the model fits $w_{v_p} = +0.2652$ (constrained) and $+0.2919$ (unconstrained). In the joint model, $Z_{\text{dormancy}}$ absorbs the positive mule signal, leaving $V_p$'s residual gradient facing negative due to the student false positives.

---

## 2. Hypothesis Testing & Diagnostic Findings

| Diagnostic Hypothesis | Result | Evidence / Finding |
| :--- | :--- | :--- |
| **H1: $V_p$ is constant or all-zero in train?** | **REJECTED** | `train.csv` has 101 non-zero values, $\mu = 0.0019$, $\sigma = 0.0257$, $\max = 0.7808$. |
| **H2: Dropped by feature standardizer?** | **REJECTED** | $\sigma = 0.025687 > 10^{-8}$. Standardized values $x_{\text{norm}} \in [-0.074, 30.32]$. |
| **H3: Graph window eviction bug?** | **PARTIAL** | The rolling window is $3,600\text{s}$ (1 hour). In `train.csv`, dormant dispersal mules had inbound funding days before scoring; under `src_only` scoring, $W_{\text{in}} = 0$ at scoring time $\implies V_p = 0.0$. |
| **H4: Flagship scenario placement bug?** | **CONFIRMED** | `konnagar_scam` occurred on 2026-11-18 (Day 7). It is 100% in `val.csv`. Zero high-velocity fraud chains were in `train.csv`. |
| **H5: Unconstrained weight is negative?** | **CONFIRMED** | Unconstrained fit yields $w_{v_p} = -0.1000$. Lower bound constraint $w \ge 0$ pins it to $0.0000$. |
| **H6: Masked by $Z_{\text{dormancy}}$?** | **CONFIRMED** | Fitting without $Z_{\text{dormancy}}$ restores $w_{v_p} = +0.2652$. $Z_{\text{dormancy}}$ renders $V_p$ conditionally redundant on this data. |

---

## 3. $V_p$ Distribution per Split and Label

Pass-Through Velocity is defined by PRD Section 5.1 (Eq. 1):
$$V_p(u, t) = \left[ \frac{\min(W_{\text{in}}, W_{\text{out}})}{W_{\text{in}} + \epsilon} \right] \cdot \exp(-\lambda \cdot \tau_{\text{hold}}), \quad \text{where } \lambda = 0.005\text{ s}^{-1}, \epsilon = 1.0\text{ INR}$$

### A. Training Split (`train.csv`, $N = 4,461$)
| Cohort / Role | Row Count | Zeros ($V_p = 0$) | Non-Zero Count | Pct Zeros | Mean $V_p$ | Std Dev | Median | 75th Pct | 95th Pct | Max $V_p$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mule** (`is_mule = 1`) | 101 | 88 | 13 | 87.13% | **0.0076** | 0.0204 | 0.0000 | 0.0000 | 0.0614 | **0.0791** |
| **Normal Retail** (`is_mule = 0`) | 4,355 | 4,272 | 83 | 98.09% | 0.0011 | 0.0168 | 0.0000 | 0.0000 | 0.0000 | 0.5838 |
| **Student Pass-Through** | 5 | 0 | 5 | 0.00% | **0.5611** | 0.1565 | 0.5602 | 0.6193 | 0.7485 | **0.7808** |
| **Kirana Merchant** | 0* | - | - | - | - | - | - | - | - | - |

*\*Note on Merchants:* In the central risk relay, genuine Kirana merchants are exclusively payment recipients ($8,245$ inbound edges, $0$ outbound edges). Under `src_only` edge scoring, merchants do not generate outbound edges and thus have $0$ rows in the split tables. When evaluated at the node level across the full graph, all $436$ simulated merchants have $W_{\text{out}} = 0 \implies V_p = 0.0000$ exactly (100% zeros).

### B. Validation Split (`val.csv`, $N = 7,385$)
| Cohort / Role | Row Count | Zeros ($V_p = 0$) | Non-Zero Count | Pct Zeros | Mean $V_p$ | Std Dev | Median | 75th Pct | 95th Pct | Max $V_p$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mule** (`is_mule = 1`) | 126 | 119 | 7 | 94.44% | **0.0344** | 0.1535 | 0.0000 | 0.0000 | 0.0299 | **0.7635** |
| **Normal Retail** (`is_mule = 0`) | 7,253 | 7,210 | 43 | 99.41% | 0.0008 | 0.0216 | 0.0000 | 0.0000 | 0.0000 | 0.8291 |
| **Student Pass-Through** | 6 | 0 | 6 | 0.00% | **0.6114** | 0.1071 | 0.5773 | 0.6752 | 0.7591 | **0.7795** |
| **Kirana Merchant** (Node eval) | 436 | 436 | 0 | 100.00% | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

*Key Observation:* In `val.csv`, the Konnagar scam chain finally appears! The 4 active forwarding hops have $V_p \in [0.7263, 0.7635]$, including SYN-0042 ($V_p = 0.7635$).

### C. Test Split (`test.csv`, $N = 7,973$)
| Cohort / Role | Row Count | Zeros ($V_p = 0$) | Non-Zero Count | Pct Zeros | Mean $V_p$ | Std Dev | Median | 75th Pct | 95th Pct | Max $V_p$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mule** (`is_mule = 1`) | 156 | 141 | 15 | 90.38% | **0.0038** | 0.0233 | 0.0000 | 0.0000 | 0.0074 | **0.1916** |
| **Normal Retail** (`is_mule = 0`) | 7,812 | 7,710 | 102 | 98.69% | 0.0014 | 0.0241 | 0.0000 | 0.0000 | 0.0000 | 0.7907 |
| **Student Pass-Through** | 5 | 0 | 5 | 0.00% | **0.6982** | 0.0734 | 0.6785 | 0.7676 | 0.7744 | **0.7761** |
| **Kirana Merchant** (Node eval) | 436 | 436 | 0 | 100.00% | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

---

## 4. Correlation Between $V_p$ and $Z_{\text{dormancy}}$

| Dataset / Cohort | Sample Size ($N$) | Pearson Correlation ($r$) | Spearman Rank Correlation ($\rho$) | Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **Train: All Observations** | 4,461 | **+0.3902** | **+0.0794** | Moderate linear correlation driven by extreme outliers. |
| Train: Mules Only | 101 | **+0.9483** | **+0.5748** | Mules that awaken and disperse show simultaneous spikes. |
| Train: Student Only | 5 | **+0.6034** | **+0.6000** | High tuition amounts cause both high $V_p$ and $Z_{\text{dormancy}}$. |
| Train: Normal Retail Only | 4,355 | **+0.0250** | **+0.0364** | Essentially orthogonal in routine retail payments. |
| **Val: All Observations** | 7,385 | **+0.4510** | **+0.1047** | Strengthened by Konnagar high-velocity, high-dormancy hops. |
| Val: Mules Only | 126 | **+0.5177** | **+0.3462** | Significant co-activation across scam chains. |
| Val: Student Only | 6 | **+0.9246** | **+0.9429** | Near-perfect monotonic co-occurrence. |
| Val: Normal Retail Only | 7,253 | **+0.0294** | **+0.0816** | Uncorrelated baseline. |
| **Test: All Observations** | 7,973 | **+0.1453** | **+0.0443** | Weak overall correlation. |
| Test: Mules Only | 156 | **+0.5730** | **+0.4978** | Moderate correlation in test-set dispersal mules. |
| Test: Student Only | 5 | **+0.4488** | **+0.3000** | Positive association. |
| Test: Normal Retail Only | 7,812 | **+0.0075** | **+0.0106** | Zero correlation in genuine population. |
| **Kirana Merchants (All Splits)** | 436 | **Undefined (NaN)** | **Undefined (NaN)** | $V_p = 0.0$ is constant ($\sigma_{V_p} = 0$), so correlation is undefined. |

---

## 5. Why the Dashboard Shows $V_p = 0.7635$ for SYN-0042 while Model Weight is Zero

In View 2 (War Room Dossier for Case SYN-0042):
1. **Measured Graph Reality ($V_p = 0.7635$):**
   - Case `SYN-0042` represents Hop 2 of the Konnagar scam (`ACC_BANK_C_002001`, token `fd3e89a0c32e407b...`, transaction `EDGE-8703C041822755DA`).
   - At 14:15:53 UTC, Hop 2 received ₹500,017.31 from Hop 1.
   - At 14:16:44 UTC (exactly **51 seconds later**), Hop 2 forwarded ₹500,017.31 onward to Hop 3.
   - The Temporal Graph Engine correctly evaluated the PRD formula:
     $$V_p = \frac{\min(500017.31, 500017.31)}{500017.31 + 1.0} \cdot \exp(-0.005 \cdot 51) = 0.999998 \cdot 0.7749 = 0.7635$$
   - The dashboard feature card displays this **ground-truth physical measurement** ($V_p = 0.7635$).
2. **Model Contribution Calculation ($C_{v_p} = 0.0000$):**
   - The risk score contribution for feature $i$ is computed as:
     $$C_i = w_i \cdot \left( \frac{x_i - \mu_i}{\sigma_i} \right)$$
   - For $V_p$, the normalized z-score of SYN-0042 is:
     $$x_{\text{norm}} = \frac{0.7635 - 0.001903}{0.025687} = +29.648\sigma$$
   - However, because the trained weight $w_{v_p} = 0.0000$, the linear contribution is:
     $$C_{v_p} = 0.0000 \cdot (+29.648) = \mathbf{0.0000\text{ risk}}$$
   - Consequently, the dashboard displays $V_p = 0.7635$, but shows delta as `"High Inflow Velocity"` (advisory text) rather than a positive numeric risk contribution.
3. **What Actually Drives SYN-0042's Risk Score?**
   - SYN-0042's PRIORITY score ($P = 0.9892$) is driven **entirely by $Z_{\text{dormancy}}$**:
     $$C_{z_{\text{dormancy}}} = 0.4753 \cdot \left(\frac{1567.46 - 12.0228}{104.5130}\right) = 0.4753 \cdot (+14.88) = \mathbf{+7.0744\text{ log-odds}}$$
   - Even though $V_p$ was designed as the flagship graph feature for rapid pass-through layering, the linear model on this synthetic dataset completely ignores it in favor of account dormancy.

---

## 6. Optimization Dynamics: Model Weight Sensitivity

To demonstrate that the zero weight is an artifact of the training data composition and sign bounding, multiple regularization experiments were conducted on `train.csv`:

| Configuration | $w_{v_p}$ | $w_{h_{\text{out}}}$ | $w_{z_{\text{dormancy}}}$ | $w_{m_{\text{local}}}$ | Intercept $b$ | Explanation |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Current Baseline (Constrained, $\alpha=0.1$)** | **0.0000** | +0.0116 | +0.4753 | -0.0489 | -2.5191 | Hits lower bound $w_{v_p} \ge 0$. |
| **Unconstrained ($\alpha=0.1$, no sign bounds)** | **-0.1000** | -0.3622 | +0.2842 | +0.3086 | -0.2393 | Optimizer seeks negative $V_p$ to discount students. |
| **Unconstrained ($\alpha=0.01$)** | **-0.3678** | -0.7382 | +0.4663 | +0.5160 | -0.2393 | Strongly negative with lighter regularization. |
| **Unconstrained ($\alpha=0.001$)** | **-0.7764** | -0.8449 | +0.6010 | +0.5732 | -0.2393 | Deep negative optimum driven by student false positives. |
| **Without $Z_{\text{dormancy}}$ (Unconstrained, $\alpha=0.1$)** | **+0.2919** | -0.1610 | — | +0.2414 | -0.2393 | In absence of $Z_{\text{dormancy}}$, $V_p$ becomes positive. |
| **Without $Z_{\text{dormancy}}$ (Constrained, $\alpha=0.1$)** | **+0.2652** | -0.0975 | — | 0.0000 | -0.1589 | $V_p$ is active and positive when not masked. |
| **$V_p$ Alone (Univariate Logistic Regression)** | **+0.2389** | — | — | — | -0.2393 | Univariate $V_p$ correlation is positive. |

---

## 7. Strategic Recommendations

> **CRITICAL POLICY:** In accordance with the project instructions, **zero modifications are applied to the model, training code, or dataset in this turn**. The following recommendations are provided for architectural planning in subsequent development phases.

### Recommendation 1: Cross-Split Multi-Hop Scenario Distribution
* **Problem:** Placing the entire Konnagar scam scenario in the validation split starved the training set of high-velocity fraud chains, leaving only innocent students to populate the high-$V_p$ regime in training.
* **Proposal:** Ensure synthetic multi-hop scam scenarios are generated across both training and validation timeframes (e.g., Scenario 1A in train, Scenario 1B in val), so the training optimizer observes positive labels at high velocity ($V_p > 0.70$).

### Recommendation 2: Student Feature Orthogonalization
* **Problem:** Genuine student tuition fee payments mirror rapid pass-through topology ($V_p \approx 0.75$).
* **Proposal:** Students have distinct non-topological features:
  - Account age: Students are typically $< 1$ year old, while aged mules have $> 3$ years of dormant history.
  - Ticket size & Counterparties: Student tuition goes to verified educational nodal accounts or specific MCC codes.
  - Retraining with a high-velocity fraud scenario in `train.csv` will allow the model to learn a positive $w_{v_p}$ while relying on $M_{\text{local}}$ and account baselines to separate students.

### Recommendation 3: Non-Linear Interaction / Two-Stage Architecture
* **Problem:** In a linear logistic regression with $L_2$ regularization, an unbounded 1,500$\sigma$ feature ($Z_{\text{dormancy}}$) completely swamps a bounded $[0, 1]$ graph metric ($V_p$).
* **Proposal:** 
  1. Use log-compressed dormancy: $Z_{\text{log}} = \log(1 + \max(0, Z_{\text{dormancy}}))$.
  2. Implement an interaction term: $V_p \times Z_{\text{log}}$ (capturing accounts that *both* awakened from dormancy *and* transferred funds with high velocity).
  3. Or adopt a two-stage hurdle scoring architecture: Stage 1 evaluates graph structural velocity ($V_p, H_{\text{out}}$); Stage 2 adjusts for account-level merchant stability ($M_{\text{local}}$) and dormancy ($Z_{\text{dormancy}}$).

### Recommendation 4: Model Card & Traceability Disclosure
* Disclose in `docs/model_card.md` that in version 1.0.0, $w_{v_p} = 0.0$ due to the sign-constrained boundary under the current temporal split, and that case triage relies primarily on $Z_{\text{dormancy}}$ and $H_{\text{out}}$ for synthetic risk ranking.
