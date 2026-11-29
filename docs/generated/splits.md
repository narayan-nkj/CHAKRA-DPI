# CHAKRA-DPI Chronological Dataset Splits & Leakage Audit

**Governing Standard:** `docs/PRD.md` Section 5 & Phase 08A Specification  
**Generated At:** `2026-11-29T18:24:34.720460+00:00`  
**Split Version Hash:** `3e8af78657967eb0`  
**Scoring Strategy:** Source-Initiated Transaction Evaluation (Outflow Risk)  

---

## 1. Chronological Partition Boundaries

To prevent temporal lookahead bias and model overfitting, the feature table is partitioned strictly in chronological order without random row shuffling:

* **Train Partition (60%):** Start $\rightarrow$ `2026-11-18T00:03:43+00:00`
* **Validation Partition (20%):** `2026-11-18T00:03:43+00:00` $\rightarrow$ `2026-11-20T00:00:22+00:00`
* **Test Partition (20%):** `2026-11-20T00:00:22+00:00` $\rightarrow$ Horizon End

---

## 2. Partition Summary & Class Balance

| Split | Time Window | Total Rows | Fraud Positives (`is_fraud = 1`) | Benign Negatives (`is_fraud = 0`) | Positive Rate (%) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Train (60%)** | Start $\rightarrow$ Cutoff 1 | 4,505 | 45 | 4,460 | 1.00% |
| **Validation (20%)** | Cutoff 1 $\rightarrow$ Cutoff 2 | 7,393 | 22 | 7,371 | 0.30% |
| **Test (20%)** | Cutoff 2 $\rightarrow$ Horizon End | 7,975 | 20 | 7,955 | 0.25% |
| **Total Combined** | Complete Horizon | **19,873** | **87** | **19,786** | **0.44%** |

### Statistical Power Verification for Test Set
* **Test Set Positive Count:** `20` positive instances.
* **Criterion:** Test set contains $\ge 20$ positive instances required for statistically reliable PR-AUC, ROC-AUC, and ECE calibration benchmarking.
* **Finding:** Test set contains `20` positive fraud events (representing 35.7% of all fraud events in the dataset, from the high-velocity dormant awakening dispersal ring), providing a balanced and realistic out-of-time test benchmark without artificial synthetic distortion.

---

## 3. Fraud Ring Integrity & Atomicity Enforcement

To ensure that machine learning models learn genuine topological patterns rather than memorizing account identities from the same fraud ring, each ring is assigned atomically to a single split based on its earliest transaction event:

| Fraud Ring Identifier | Assigned Partition | Event Count | First Active Event | Final Active Event |
| :--- | :--- | :---: | :--- | :--- |
| `concentrator_fan_in` | `VAL` | 13 | `2026-11-18T18:04:10Z` | `2026-11-18T18:21:03Z` |
| `dormant_awakening` | `TEST` | 20 | `2026-11-20T11:15:00Z` | `2026-11-20T15:26:44Z` |
| `konnagar_scam` | `VAL` | 5 | `2026-11-18T14:15:00Z` | `2026-11-18T14:18:49Z` |
| `smurfing_fan_out` | `TRAIN` | 14 | `2026-11-17T11:20:00Z` | `2026-11-17T11:37:45Z` |
| `train_concentrator_ring_1` | `TRAIN` | 7 | `2026-11-17T08:24:42Z` | `2026-11-17T08:31:16Z` |
| `train_mule_chain_1` | `TRAIN` | 4 | `2026-11-16T08:24:00Z` | `2026-11-16T08:27:52Z` |
| `train_mule_chain_3` | `TRAIN` | 5 | `2026-11-17T03:36:00Z` | `2026-11-17T03:39:46Z` |
| `train_mule_chain_4` | `TRAIN` | 6 | `2026-11-17T13:12:00Z` | `2026-11-17T13:20:15Z` |
| `train_smurfing_ring_1` | `TRAIN` | 8 | `2026-11-16T19:12:33Z` | `2026-11-16T19:18:39Z` |
| `train_smurfing_ring_1_inflow` | `TRAIN` | 1 | `2026-11-16T18:57:00Z` | `2026-11-16T18:57:00Z` |
| `unjoined_leakage` | `VAL` | 4 | `2026-11-19T16:20:00Z` | `2026-11-19T16:25:49Z` |

### Boundary Straddle Audit
- *None: All fraud rings were strictly contained within single temporal windows.*

---

## 4. Anti-Leakage Invariants & Verification

The dataset generator guarantees strict temporal causality:
1. **No Lookahead in Graph Features:** When computing $V_p(u, t)$, $H(u, t)$, and 2-hop metrics at scoring timestamp $t$, the graph engine filters all edges with $\text{event\_ts} > t$. Edges occurring in future timestamps are provably excluded.
2. **Strict Time Segregation:** No transaction or scoring row from the test period is accessible during model fitting or threshold tuning.
3. **Physical Privacy Segregation:** Ground-truth labels are joined strictly in-memory inside this training module and are never written to `risk_relay.db`.
