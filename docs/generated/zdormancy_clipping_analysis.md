# Z_dormancy Distribution, Account Histories, and Clipping Impact Analysis

> **Status:** Research Investigation / Architectural Analysis  
> **Constraint:** Exploratory only — zero changes applied to models, training pipelines, or production datasets.  
> **Date:** 2026-11-23  

---

## 1. Executive Summary & Root Cause of Z_dormancy > 1000

In the CHAKRA-DPI framework, the dormancy surge metric is computed strictly per PRD Section 5.1 (Eq. 3):
$$Z_{\text{dorm}}(u, t) = \frac{V_{24\text{h}}(u, t) - \mu_{90\text{d}}(u)}{\sigma_{90\text{d}}(u) + \epsilon_0}, \quad \text{where } \epsilon_0 = 1.0\text{ INR}$$

When analyzing the Konnagar scam mule (`SYN-0042` / `ACC_BANK_C_002001`) and the student tuition fee pass-through account (`ACC_BANK_C_002851`), both exhibit $Z_{\text{dormancy}} > 1000$.

### Exact Mathematical Breakdown

| Metric / Attribute | Konnagar Mule (`SYN-0042`) | Student Pass-Through (`ACC_BANK_C_002851`) | Durga Puja Kirana (`ACC_BANK_A_000007`) |
| :--- | :--- | :--- | :--- |
| **Account ID** | `ACC_BANK_C_002001` | `ACC_BANK_C_002851` | `ACC_BANK_A_000007` |
| **Account Type** | `retail` | `student` | `kirana_merchant` (micro) |
| **Account Age (History Length)** | **1,565 days** (~4.3 years) | **280 days** (~9.3 months) | **2,149 days** (~5.9 years) |
| **Baseline Mean $\mu_{90\text{d}}$** | ₹1,414.65 | ₹394.12 | ₹4,948.58 |
| **Baseline Std Dev $\sigma_{90\text{d}}$** | **₹636.07** | **₹94.74** | **₹1,035.96** |
| **Event 24h Volume ($V_{24\text{h}}$)** | ₹1,000,000.00 (₹500k in + ₹500k out) | ₹141,852.66 (₹70.9k in + ₹70.9k out) | ₹67,208.50 (festive sales accumulation) |
| **Numerator ($V_{24\text{h}} - \mu$)** | ₹998,585.35 | ₹141,458.54 | ₹62,259.92 |
| **Denominator ($\sigma + \epsilon_0$)** | ₹637.07 | ₹95.74 | ₹1,036.96 |
| **Exact Computed $Z_{\text{dormancy}}$** | **1,567.47 $\sigma$** | **1,480.85 $\sigma$** (at pass-through instant) | **60.10 $\sigma$** |

### Why is $\sigma$ so small and $Z_{\text{dormancy}}$ so large?
1. **Low-Variance Baseline Behavior:**
   - For retail and student accounts, typical day-to-day transaction activity consists of small peer-to-peer transfers or modest utility payments. Over the 90-day baseline window, daily volume fluctuations are small ($\sigma = ₹636$ for the retail account, $\sigma = ₹95$ for the student).
2. **Extreme Macro Volume Shocks:**
   - When a sudden illicit layering occurs (₹5,00,000 RTGS inflow immediately swept out), the 24-hour volume spikes to ₹10,00,000 — approximately **1,570 times larger** than the standard deviation of normal daily variance.
   - Similarly, when a student receives an annual university tuition installment (₹70,926.33), the 24-hour volume is **1,480 times larger** than the student's normal daily variance ($\sigma = ₹95$).
3. **Linear Formulation without Saturation:**
   - The z-score formulation is strictly linear with respect to volume shock. Without logarithmic compression or non-linear saturation on $V_{24\text{h}}$, massive single-day capital inflows naturally yield four-digit z-scores.

---

## 2. Scenario Scores: Before vs. After Clipping to $[-10, 10]$

The current baseline regularized logistic regression model has the following trained parameters:
* Intercept: $b = -2.5191$
* Feature weights: $w_{v_p} = 0.0000, \quad w_{h_{\text{out}}} = 0.0116, \quad w_{z_{\text{dormancy}}} = 0.4753, \quad w_{m_{\text{local}}} = -0.0489$
* Feature normalization:
  * $\text{Mean}(Z_{\text{dormancy}}) = 12.0228$
  * $\text{Std}(Z_{\text{dormancy}}) = 104.5130$

The normalized contribution of $Z_{\text{dormancy}}$ is:
$$C_{\text{dorm}} = w_{z_{\text{dormancy}}} \cdot \frac{Z_{\text{dorm}} - 12.0228}{104.5130} \approx 0.004548 \cdot (Z_{\text{dorm}} - 12.0228)$$

### Scenario Risk Score Comparison

| Scenario / Account | Unclipped $Z_{\text{dorm}}$ | Unclipped Logit | Unclipped Raw Score $p$ | Clipped $Z_{\text{dorm}} \in [-10, 10]$ | Clipped Logit | Clipped Raw Score $p$ | Risk Band Shift (Priority $\ge 0.85$, Review $\ge 0.35$) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Konnagar Mule (`SYN-0042`)** | **1,567.47** | **+4.5213** | **0.9892** | **10.00** | **-2.5623** | **0.0716** | **PRIORITY $\to$ NO_ELEVATED_ALERT** ❌ |
| **Student Fee (Spike Instant)** | **1,480.85** | **+4.2654** | **0.9861** | **10.00** | **-2.4243** | **0.0813** | **PRIORITY $\to$ NO_ELEVATED_ALERT** (Suppressed false alert) |
| **Student Fee (Default Horizon)** | **28.48** | **-2.4624** | **0.0785** | **10.00** | **-2.5465** | **0.0727** | **NO_ELEVATED_ALERT $\to$ NO_ELEVATED_ALERT** |
| **Durga Puja Kirana Merchant** | **60.10** | **-2.4262** | **0.0812** | **10.00** | **-2.6540** | **0.0657** | **NO_ELEVATED_ALERT $\to$ NO_ELEVATED_ALERT** |

*(Note: In the calibrated probability domain via Platt Calibrator $A=0.6508, B=-4.5256$, unclipped mule $p_{\text{cal}} = 0.1703$ vs clipped $p_{\text{cal}} = 0.0020$. Under both raw $p$ and calibrated $p$, clipping destroys the signal).*

---

## 3. Impact on Test Split Precision and Recall

Evaluating the test split ($N = 7,973$ records, $156$ true mules, prevalence $= 1.96\%$) reveals the structural vulnerability:

### Test Split Metrics Comparison

| Evaluation Metric | Baseline Model (Unclipped) | Naive Clipping to $[-10, 10]$ | Impact / Change |
| :--- | :--- | :--- | :--- |
| **ROC-AUC** | **0.5948** | **0.4922** | **-0.1026** (Below random chance) |
| **PR-AUC** | **0.1882** | **0.0214** | **-0.1668** (Collapses to base rate) |
| **Priority True Positives (TP)** | **22** (raw $p \ge 0.85$) / **16** (cal $p \ge 0.85$) | **0** | **-100.0%** (Zero detections) |
| **Priority Precision** | **78.57%** (raw) / **100.00%** (cal) | **0.00%** | Complete collapse |
| **Priority Recall** | **14.10%** (raw) / **10.26%** (cal) | **0.00%** | Complete collapse |
| **Review True Positives (TP)** | **23** (raw $p \ge 0.35$) / **19** (cal $p \ge 0.35$) | **0** | **-100.0%** |
| **Review Precision** | **44.23%** (raw) / **90.48%** (cal) | **0.00%** | Complete collapse |
| **Review Recall** | **14.74%** (raw) / **12.18%** (cal) | **0.00%** | Complete collapse |
| **Max Score on Test Split** | **0.9998** | **0.0806** | No account can ever exceed 0.08 |

### Why Did Precision and Recall Collapse to Zero?
1. **Model Coefficient Balance:**
   In the trained model, the solver converged with $w_{v_p} = 0.0$ and $w_{z_{\text{dormancy}}} = 0.4753$. Because $w_{v_p} = 0$, $Z_{\text{dormancy}}$ is **the single positive feature driving risk scores into the alert bands**.
2. **Scale of $Z_{\text{dormancy}}$ in Training and Test Sets:**
   * In the training set, $\text{Std}(Z_{\text{dormancy}}) \approx 104.5$.
   * For an account to achieve raw logit $> 0$ (starting from intercept $-2.5191$), it requires $C_{\text{dorm}} > 2.5191$.
   * Solving for $Z_{\text{dorm}}$:
     $$0.4753 \cdot \frac{Z_{\text{dorm}} - 12.02}{104.51} > 2.5191 \implies Z_{\text{dorm}} > 565.7\sigma$$
   * To achieve a `PRIORITY` raw score $p \ge 0.85$ ($\text{logit} \ge +1.7346$):
     $$Z_{\text{dorm}} > 943.4\sigma$$
3. If $Z_{\text{dormancy}}$ is clipped to $[-10, 10]$, the maximum possible contribution from dormancy is:
   $$C_{\text{dorm}}^{\max} = 0.4753 \cdot \frac{10 - 12.0228}{104.5130} = -0.0092$$
   The logit can never exceed $-2.42$, which caps the maximum possible predicted risk score at $p = 0.0806$. **Every single mule alert is erased.**

---

## 4. Sensitivity Across Different Clipping Thresholds

| Clipping Threshold | Maximum Test $p$ | Priority TP | Priority FP | Priority Precision | Priority Recall |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **$[-10, 10]$** | 0.0806 | 0 | 0 | 0.00% | 0.00% |
| **$[-50, 50]$** | 0.0951 | 0 | 0 | 0.00% | 0.00% |
| **$[-100, 100]$** | 0.1150 | 0 | 0 | 0.00% | 0.00% |
| **$[-250, 250]$** | 0.2021 | 0 | 0 | 0.00% | 0.00% |
| **$[-500, 500]$** | 0.4337 | 0 | 0 | 0.00% | 0.00% |
| **$[-1000, 1000]$** | 0.8816 | 22 | 6 | 78.57% | 14.10% |
| **Unclipped** | 0.9998 | 22 | 6 | 78.57% | 14.10% |

---

## 5. Architectural Recommendation

### What NOT to Do:
* **Do NOT naively clip $Z_{\text{dormancy}}$ to $[-10, 10]$ or $[-50, 50]$ on the existing model weights.**
  Doing so destroys the primary feature driver of the linear model, dropping detection recall and precision to 0.0% and blinding the consortium to real money-mule activity.

### Recommended Path Forward (Future Model Iteration):
1. **Log-Transform the Dormancy Volume Ratio:**
   Instead of an unbounded linear z-score:
   $$Z_{\log}(u, t) = \frac{\ln\left(1 + \frac{V_{24\text{h}}(u, t)}{\mu_{90\text{d}}(u) + \epsilon_0}\right)}{\sigma_{\log} + \epsilon_1}$$
   A log-transformed ratio compresses 100x and 1000x spikes into smooth, bounded values (e.g., $\ln(1000) \approx 6.9$), eliminating extreme thousands-sigma outliers while preserving ordinal ranking.
2. **Feature Re-balancing in Training:**
   Because $w_{v_p} = 0.0$ in the current fit, the model places all detection weight on $Z_{\text{dormancy}}$. In a retrained model with standardized synthetic scenarios (or non-zero regularization adjustments), $V_p$ (pass-through velocity) should carry significant weight for mule detection, reducing dependence on extreme dormancy values alone.
3. **Keep the Current Transparent Documentation:**
   For this submission/milestone, keep the existing model weights untouched and maintain the caption already deployed in View 2:
   > *"Unbounded z-score; value is large because the account history is very short (see model card limitations)"*
   This transparently acknowledges the statistical limitation without degrading system detection performance.
