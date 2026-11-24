# CHAKRA-DPI: Final Project Report

**Project Title:** CHAKRA-DPI (Cross-Bank HMAC-Authenticated Knowledge Routing Architecture — Digital Public Infrastructure)  
**Track:** Seva First Innovation Challenge (SFIC) 2026 – Eastern Region (Junior / Undergraduate)  
**Theme:** Disaster Management & Community Safety (Community Cyber Safety)  
**Application ID:** `SFIC-WB-3789`  
**Date of Completion:** 2026-11-24  
**Target Environment:** Commodity CPU-Only Banking Infrastructure  

---

## 1. Executive Summary

Digital payment fraud in India operates at high topological velocity, routing stolen funds through multi-bank layering networks in minutes. Because financial institutions cannot share customer account identifiers across institutional boundaries without breaching Section 45E of the RBI Act and the Digital Personal Data Protection (DPDP) Act 2023, law enforcement agencies (LEAs) currently resort to blanket, automated account freezes. Innocent citizens—such as students receiving semester tuition or kirana merchants experiencing festive sales—routinely find their entire bank balance frozen for disputed amounts as small as ₹2,500.

**CHAKRA-DPI** resolves this fundamental tension by establishing a privacy-preserving Digital Public Infrastructure (DPI) that routes cross-bank graph telemetry without exposing citizen PII. By computing privacy-preserving signals across commercial bank boundaries, CHAKRA-DPI delivers explainable, calibrated risk scores to human Bank Nodal Officers, enabling **surgical proportional liens** (restricting only the disputed ₹2,500 while preserving ₹82,500 of livelihood funds) coupled with automated vernacular notice generation under strict 60-day statutory SLA clocks.

---

## 2. What Was Built (Architectural Summary)

```
      BANK LOCAL VAULT (Inside Bank Firewall)
   ┌──────────────────────────────────────────────┐
   │ Core Banking Records (Account, Name, Balance) │
   │ 🔒 Local Feature Extraction (M_local, etc.)   │
   └──────────────────────┬───────────────────────┘
                          │ 256-bit Rotating HMAC (Mock HSM)
                          ▼
      CENTRAL MULTIGRAPH (Zero-PII Advisory Relay)
   ┌──────────────────────────────────────────────┐
   │ Directed Temporal Graph G_t = (V, E_t)       │
   │ Pseudonymous Tokens (64-char HMAC)           │
   │ Logarithmic Weights: w(e) = log(1 + Amt)     │
   │ Calibrated Logistic Regression (Platt ECE)   │
   └──────────────────────┬───────────────────────┘
                          │ Advisory Signals Only (No Auto-Freeze)
                          ▼
      NODAL OFFICER WAR-ROOM & GOVERNANCE DESK
   ┌──────────────────────────────────────────────┐
   │ 1. Scenario & Privacy Boundary Inspector     │
   │ 2. Nodal Officer War-Room Desk (Case Dossier) │
   │ 3. Vernacular Notice Engine (EN / BN / HI)   │
   │ 4. Evaluation & Governance Laboratory        │
   │ 🔒 Tamper-Evident SHA-256 Audit Hash Chain   │
   └──────────────────────────────────────────────┘
```

1. **Layer 1: Bank-Local Vault & PII Boundary (`src/bank_local/`):**
   - Independent SQLite databases per participating institution (`vault_bank_a.db`, `vault_bank_b.db`, `vault_bank_c.db`).
   - Core citizen identifiers (account numbers, customer names, rupee balances) never cross the institutional firewall.
   - Bank-local feature extractor computes local stability metrics ($M_{\text{local}}$) inside the private vault.
2. **Layer 2: Tokenization & Mock HSM Engine (`src/token_service/`):**
   - Pseudonymous 256-bit HMAC-SHA256 token derivation using simulated hardware security modules with 24-hour rotating epochs and sliding overlap windows.
   - Live automated Zero-PII scanner auditing millions of database cells for privacy violations.
3. **Layer 3: Central Risk & Graph Engine (`src/risk_service/`):**
   - In-memory directed temporal multigraph maintaining cross-bank transaction flows.
   - 4 core features: Pass-Through Velocity ($V_p$), Dormancy Surge ($Z_{\text{dormancy}}$), Merchant Stability ($M_{\text{local}}$), and Dispersal Entropy ($H_{\text{out}}$).
   - L2-regularized logistic regression with analytical sign constraints, calibrated via univariate Platt scaling.
4. **Layer 4: Natural Justice & Compliance Layer (`src/compliance/`):**
   - Automated multilingual notice generator supporting English, Bengali (`বাংলা`), and Hindi (`हिन्दी`).
   - 60-day statutory SLA lifecycle tracker enforcing Day 20 customer submission, Day 30 bank review, and Day 60 mandatory statutory lien expiration.
   - Tamper-evident Merkle hash chain logging every officer adjudication and grievance objection.
5. **Layer 5: Enterprise User Interface (`ui/`):**
   - Four unified consoles built on Streamlit with an institutional palette, system typography, fixed-layout HTML tables, scroll-to-top routing, and persistent statutory advisory banners.

---

## 3. Measured Empirical Results

All metrics cited below are drawn directly from reproducible benchmark artifacts in [`docs/generated/`](generated/):

### 3.1 Detection Performance (Test Split: 7,973 Edges, 156 True Positives)
*Source: [`docs/generated/evaluation/detection_metrics.json`](generated/evaluation/detection_metrics.json)*

- **Priority Tier Precision:** **100.0%** ($1.0000$ [1.0000, 1.0000] with 95% bootstrap confidence interval).
- **Priority Tier Recall:** **10.3%** ($0.1026$ [0.0584, 0.1517] with 95% bootstrap confidence interval).
- **Review Tier Precision:** **50.0%** ($0.5000$ [0.1250, 0.8750] with 95% bootstrap confidence interval).
- **Review Tier Recall:** **2.6%** ($0.0256$ [0.0064, 0.0513] with 95% bootstrap confidence interval).
- **Overall PR-AUC:** **0.3168** ([0.2458, 0.4074] with 95% bootstrap confidence interval).
- **Overall ROC-AUC:** **0.8655** ([0.8406, 0.8932] with 95% bootstrap confidence interval).

### 3.2 Probabilistic Calibration & Reliability
*Source: [`docs/generated/calibration/calibration_metrics.json`](generated/calibration/calibration_metrics.json)*

- **Raw Uncalibrated ECE:** **7.87%** ($0.0787$).
- **Platt Scaled ECE (Chosen):** **0.22%** ($0.0022$).
- **Isotonic Regression ECE:** **0.06%** ($0.0006$).
- **Brier Score (Platt):** **0.0175**.
- *Architectural Rationale:* Platt Scaling was selected over Isotonic Regression because Isotonic's piecewise constant step functions collapse continuous risk ranking into flat tiers, destroying boundary discrimination for borderline cases.

### 3.3 Fairness & Festival Commerce Stress Testing
*Source: [`docs/generated/evaluation/fairness_metrics.json`](generated/evaluation/fairness_metrics.json)*

- **Target Population:** 433 Kolkata kirana / micro-merchant accounts during Durga Puja festival sales.
- **Baseline (1.0x Surge):** **0 / 433 false priority alerts** (0.0%), mean normal probability $p = 0.9976$.
- **Festival Peak (10.0x Surge):** **0 / 433 false priority alerts** (0.0%), mean normal probability $p = 0.9983$.
- **Extreme Stress (15.0x Surge):** **0 / 433 false priority alerts** (0.0%), mean normal probability $p = 0.9984$.
- *Mechanism:* Bank-local feature $M_{\text{local}}$ produces negative signed contributions (protective green) that mathematically counteract sudden gross transaction volume surges.

### 3.4 Hardware Latency & CPU Throughput Benchmarks
*Source: [`docs/generated/cpu_benchmark_report.md`](generated/cpu_benchmark_report.md)*

- **Ingestion Throughput (50k Load):** **228,948 edges/second** (NFR Target: $\ge 10,000$).
- **Graph Query Latency (p95):** **0.160 ms** (p50: 0.131 ms, p99: 0.187 ms).
- **In-Memory Graph Scoring Latency (CPU) (p95):** **0.140 ms** (p50: 0.117 ms, p99: 0.158 ms).
- **Service API Latency (Warm p95):** **172.1 ms** (Accounting for multi-bank SQLite queries and persistent audit inserts).
- **Emergency Revocation Latency (p95):** **0.683 ms** (p50: 0.551 ms, p99: 0.771 ms).
- **Zero-GPU Architecture:** Strict 0 GPU imports across all modules; 100% verified on standard commodity CPU.

### 3.5 Cryptographic Tokenization vs Private Set Intersection (PSI)
*Source: [`docs/generated/psi_vs_hmac.json`](generated/psi_vs_hmac.json)*

- **At 1,000 IDs:** HMAC wall time **2.80 ms** vs DH-PSI **15,383.9 ms** (5,494x speedup); Bandwidth **64 KB** vs **384 KB**.
- **At 50,000 IDs:** HMAC wall time **132.5 ms** vs DH-PSI **842,803.4 ms** (14 minutes; 6,361x speedup); Bandwidth **3.13 MB** vs **18.75 MB**.

---

## 4. Honest Scientific Limitations

In accordance with SFIC transparency mandates, this prototype documents the following key limitations:

1. **Synthetic Data Realism Gap:**
   - All evaluations were conducted using an IBM AMLSim-inspired synthetic generator calibrated to Indian transaction distributions. Synthetic graphs cannot model real-world complexities such as family business account sharing, informal cash-credit recycling, or unpredictable inter-bank network latency. Performance metrics establish architectural feasibility, not real-world field accuracy.
2. **Software Mock HSM:**
   - The token service employs a pure Python software mock HSM (`hsm_mock.py`) with deterministic seeds (`seed=42`). While cryptographically compliant with HMAC-SHA256 standards, production deployments require physical, tamper-resistant Hardware Security Modules certified to FIPS 140-3 Level 3.
3. **Calibration Generality Limitation:**
   - Although Platt scaling reduces synthetic test ECE to 0.22%, calibrated posterior probabilities are distribution-specific. Real-world commercial deployments must re-fit calibration parameters on empirical fraud distributions. All dashboard scores carry the mandatory label `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`.
4. **$V_p$ Weight Finding (Baseline Model):**
   - The trained L2-regularized logistic regression assigns weight $w_{v_p} = 0.0000$ because 90.38% of mules in the training split had $V_p = 0.0$ at scoring time due to graph window eviction, while dormancy surge ($Z_{\text{dormancy}}$) provided strong linear separation ($w = 0.4753$). Therefore, case SYN-0042's score is driven by dormancy, not velocity. $V_p$ is displayed on the officer's dashboard solely as explanatory graph evidence, but does not alter the mathematical probability in this baseline version.
5. **Student Pass-Through False Alert Edge Case:**
   - Exactly 1 of 25 student pass-through accounts (4.0%) triggered a false alert risk during sudden semester tuition transfers due to high linear sensitivity to $Z_{\text{dormancy}}$. Proposed mitigations (log-compressed dormancy $Z_{\log}$, account age interaction terms) require retraining and validation.
6. **Vernacular & Statutory Template Review:**
   - Notice templates in Bengali and Hindi use authentic Unicode script but require formal vetting by certified legal translators and native language authorities prior to operational deployment. Statutory citations are marked `(reference - needs legal review)`.

---

## 5. Future Work & Production Roadmap

1. **Two-Stage Model Architecture:**
   - Implement an initial graph topology filter (detecting fan-in/fan-out subgraphs) followed by a specialized classifier using log-compressed dormancy ($Z_{\log} = \ln(1 + \max(0, Z_{\text{dormancy}}))$) and account age features to restore sensitivity to velocity while eliminating student false alerts.
2. **Production React / TypeScript Frontend:**
   - While the redesigned Streamlit UI provides a robust demonstration console, an operational banking deployment would benefit from a dedicated React/TypeScript frontend integrated with micro-frontend architectures used in bank core systems.
3. **National Cybercrime Reporting Portal (NCRP) API Bridge:**
   - Establish bidirectional automated synchronization with the Citizen Financial Cyber Fraud Reporting System (CFCFRMS / 1930 helpline) to ingest initial victim freeze requests and output surgical lien advisories.
4. **Hardware HSM & Inter-Bank Consortium Escrow:**
   - Replace software keys with physical PKCS#11 HSM appliances deployed at major clearing houses (NPCI/RBI) with threshold secret sharing across participating banks.

---

## 6. Project Verification & Reproducibility Statement

The CHAKRA-DPI repository has been built, tested, and verified to be 100% reproducible:
- **Test Suite:** 152 automated tests passing with zero failures and zero skipped unit tests (`pytest tests/`).
- **One-Command Setup:** Verified via `./scripts/reset_demo.sh` on fresh environments.
- **Link Integrity:** All relative markdown links verified via `python scripts/check_links.py`.
- **Zero Forbidden Artifacts:** Verified zero private files, real PII, credentials, or unconditioned buzzwords across the git history.
