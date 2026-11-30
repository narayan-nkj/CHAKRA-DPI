# CHAKRA-DPI: Cross-Bank Fraud Velocity & Citizen Protection Infrastructure

**Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)**  
**Theme:** Disaster Management & Community Safety (Community Cyber Safety)  
**Target Architecture:** CPU-First, Zero-GPU, Zero PII Leakage, Human-in-the-Loop Advisory  

---

## 1. Project Summary

**CHAKRA-DPI** is a prototype software infrastructure designed to detect coordinated cross-institutional money-mule networks while protecting innocent citizens and small businesses from blanket bank account freezes.

In traditional fraud enforcement, when stolen funds flow through multiple intermediary accounts, victims report the scam and law enforcement requests blanket account liens, freezing 100% of an account's balance. This frequently immobilizes innocent local retail merchants (such as Kolkata Kirana stores receiving routine customer payments) and students receiving legitimate tuition remittances.

CHAKRA-DPI addresses this through:
1. **Zero-PII Pseudonymous Relaying:** Bank-local identities are converted inside bank firewalls into epoch-scoped HMAC-SHA-256 tokens. No customer names, account numbers, Aadhaar, phone numbers, or raw account balances cross the bank boundary into the central relay.
2. **Temporal Graph Velocity Scoring ($V_p, H_{\text{out}}, Z_{\text{dormancy}}, M_{\text{local}}$):** Detects rapid pass-through dispersal hops across banking institutions in a sliding time window.
3. **Local Merchant & Livelihood Safeguards ($M_{\text{local}}$):** Measures repeat customer stability and absence of rapid outward sweeps to actively suppress false positive alerts on legitimate commerce.
4. **Surgical Disputed Lien Arithmetic:** Advises human officers to restrict only the specific disputed inflow (e.g., ₹2,500) while leaving the remaining balance (e.g., ₹85,000 of ₹87,500 (97.14 percent) unrestricted, ₹2,500 disputed (2.86 percent)) freely accessible for daily livelihood.
5. **Vernacular Notices & Statutory Timeline Tracking:** Generates customer advisories in English, Bengali, and Hindi, and tracks the 60-day statutory resolution timeline ($t_0 \to 20\text{d} \to 30\text{d} \to 60\text{d}$) under an append-only, SHA-256 hash-chained compliance ledger.

### Project History
This prototype was originally prepared for another innovation challenge and has been adapted and extended for the Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS). The code and results in this repository are the same synthetic-data prototype described in this README.

---

## 2. Mandatory Guardrails & Non-Negotiable Invariants

> [!IMPORTANT]
> **Core Architectural Guardrails:**
> 1. **Synthetic Data Only:** The entire platform operates strictly on synthetic transaction logs generated via an IBM AMLSim-inspired engine. No live banking APIs or real citizen data are used.
> 2. **Advisory Only — Human-in-the-Loop:** All outputs are advisory risk determinations ($p \in [0, 1]$). Human bank nodal officers and competent authorities make all enforcement decisions.
> 3. **No Automated Freezes or Liens:** Under **NO circumstances** does automated fund freeze, lien placement, or account blocking code exist in the codebase. All probe requests to freeze routes return HTTP 404.
> 4. **No PII Across the Boundary:** Central risk relay databases (`data/central/risk_relay.db`) store only 64-character pseudonymous HMAC tokens and monotonic log-amounts ($\log(1+\text{INR})$).
> 5. **Tokens are Pseudonymous, Not Anonymous:** Deterministic HMAC hashes are pseudonymous within an active epoch and allow graph edge reconstruction. True mathematical anonymity is not claimed.
> 6. **Zero Demographic or Protected Attributes:** Gender, religion, caste, language, and geographic location are mathematically excluded from ML feature vectors and enforced via automated unit tests.
> 7. **CPU-First / Zero GPU Dependency:** All synthetic data generation, NetworkX graph processing, logistic regression inference, and UI rendering execute entirely on standard laptop CPUs.

---

## 3. System Architecture

The CHAKRA-DPI system enforces physical isolation across 4 distinct, decoupled SQLite databases:

```mermaid
flowchart TD
    subgraph Layer1["Layer 1: Bank-Local Vaults (Inside Bank Firewall)"]
        Vault["Bank Vaults (bank_a.db ... bank_e.db)<br/>• Raw PII (Name, Account No, Balance)<br/>• Local Features (Z_dormancy, M_local)<br/>• Local Token Map (Token ↔ Acct ID)"]
    end

    subgraph Layer2["Layer 2: Mock Key Management Service"]
        KMS["Mock HSM / KMS (hsm_mock.db)<br/>• 256-bit Mock Epoch Secret Keys<br/>• Sliding 24h Dual-Key Overlap Window<br/>• Emergency Key Revocation Engine"]
    end

    subgraph Layer3["Layer 3: Central Risk Relay & Graph Engine"]
        Central["Central Risk Relay (risk_relay.db)<br/>• Zero-PII Pseudonymous Edges<br/>• In-Memory NetworkX Multigraph G_t<br/>• Pass-Through Velocity (V_p) & Entropy<br/>• Regularized LR Scoring + Platt Calibration"]
    end

    subgraph Layer4["Layer 4: Nodal Officer Console & Compliance Ledger"]
        Audit["Compliance Ledger (compliance_ledger.db)<br/>• Human Decision Capture (Refer / Clear)<br/>• Vernacular Notices (EN, BN, HI)<br/>• 60-Day RBI Annex III SLA Clock<br/>• Append-Only SHA-256 Hash Chain"]
    end

    Vault -->|"Normalized ID Request"| KMS
    KMS -->|"Epoch-Scoped HMAC Token"| Vault
    Vault -->|"Pseudonymous Edge (Token A, Token B, log(Amt), dt)<br/>ZERO RAW PII"| Central
    Central -->|"Advisory Score Band + Explanations"| Audit
```

### 3.1 Optional AWS Cloud Integration (Amazon S3 & AWS KMS)

CHAKRA-DPI includes an optional, production-ready AWS cloud integration layer:
* **Amazon S3:** Append-only cloud archival of cryptographically hash-chained audit receipts and verified model artifact backup/restore (`data/models/baseline_lr.json`).
* **AWS KMS:** Optional FIPS 140-3 Level 3 hardware envelope encryption for rotating epoch token secrets (`CiphertextBlob` stored in SQLite; plaintext keys exist in volatile RAM only).
* **Offline-Default Guarantee:** The AWS integration defaults to `false` (`aws.enabled: false`). Without credentials or cloud connectivity, the entire prototype functions 100% offline with zero exceptions and graceful local fallback.
* **Full Documentation:** See [docs/aws_integration.md](docs/aws_integration.md) for IAM least-privilege policies, CLI setup commands, and verification tools (`scripts/aws_verify_archive.py`).

---

## 4. Quick Start Guide

### 4.1 Prerequisites
* Python 3.12 (recommended) or Python 3.11+
* Standard multi-core CPU (macOS, Linux, or WSL2)
* Docker & Docker Compose (optional, for containerized run)

### 4.2 Local Setup
```bash
# 1. Clone repository and navigate to root
git clone https://github.com/narayan-nkj/CHAKRA-DPI.git
cd CHAKRA-DPI

# 2. Set up virtual environment and install dependencies
make setup
# Or manually:
# python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

# 3. Initialize the 4 physically isolated SQLite databases and seed synthetic data
make init-db
# Or manually:
# python3 src/init_dbs.py
```

### 4.3 Running the Services Locally
```bash
# Terminal 1: Launch Central Risk Relay API (FastAPI on port 8000)
make run-api
# Or manually:
# uvicorn src.risk_service.api:app --host 0.0.0.0 --port 8000

# Terminal 2: Launch Streamlit Nodal Officer War-Room Desk (port 8501)
make run-ui
# Or manually:
# ./run_ui.sh
```
Open your browser at `http://localhost:8501` to access the War-Room console.

### 4.4 Containerized Deployment via Docker Compose
Docker deployment is verified on Apple Silicon (arm64) and standard x86_64:
```bash
# Build and start both API (8000) and Streamlit UI (8501) in background
make docker-up
# Or manually:
# docker compose up -d

# Verify container health
curl http://localhost:8000/health
curl http://localhost:8501/_stcore/health

# Stop and clean up containers (keeps data volume)
make docker-down

# To clean up containers AND wipe the persistent data volume:
docker compose down -v
```

On first boot with an empty volume, the container automatically initializes databases, generates synthetic data, trains and calibrates the baseline model, seeds demo advisory cases, and prepares evaluation reports (taking ~22 seconds). Persisted data resides in the named Docker volume `chakra_data`. Subsequent boots detect existing databases and start immediately without re-bootstrapping.

To force a fresh data bootstrap without removing the volume, start with:
```bash
CHAKRA_BOOTSTRAP=force docker compose up -d
```

### 4.5 Deploy on AWS (Planned)
Container image: runs with `docker compose up`; AWS deployment (for example ECS Fargate or EC2 with Docker) is a planned step and has not been tested here.

---

## 5. Repository Layout

```text
CHAKRA-DPI/
├── configs/                  # Pipeline and notice configuration files
│   ├── features_v1.yaml      # Feature definitions and band threshold definitions
│   ├── simulation_v1.yaml    # Bank consortium topology and scenario configs
│   └── notice_templates/     # Vernacular statutory advisory notice templates (EN, BN, HI)
├── data/                     # 4 physically isolated SQLite databases (gitignored)
│   ├── banks/                # Layer 1: Bank-local vaults (bank_a.db ... bank_e.db)
│   ├── kms/                  # Layer 2: Simulated HSM keys and access logs (hsm_mock.db)
│   ├── central/              # Layer 3: Central risk relay edge log (risk_relay.db)
│   ├── audit/                # Layer 4: Compliance audit ledger (compliance_ledger.db)
│   ├── models/               # Persisted trained model artifacts (baseline_lr.json)
│   └── splits/               # Leakage-free chronological train/val/test dataset splits
├── docs/                     # Architecture, requirements, and compliance documentation
│   ├── PRD.md                # Single source of truth: Product Requirements Document
│   ├── PROGRESS.md           # 30-day milestone tracker and phase execution log
│   ├── DECISIONS.md          # Architectural Decision Records (ADRs 001–015)
│   ├── TRACEABILITY.md       # Full requirements traceability matrix (FR-1..7, NFRs)
│   ├── model_card.md         # Comprehensive model card with evaluation metrics
│   ├── threat_model.md       # STRIDE cybersecurity and privacy threat model
│   ├── data_dictionary.md    # Database schemas and cross-boundary privacy classification
│   ├── ui_guide.md           # Nodal officer war-room user interface user manual
│   └── generated/            # Real measured evaluation reports and benchmark summaries
├── eval/                     # 4-Pillar automated evaluation suite
│   ├── evaluate_detection.py # Pillar 1: Detection performance and bootstrap CIs
│   ├── evaluate_fairness.py  # Pillar 2: Subgroup fairness & merchant surge tests
│   ├── evaluate_privacy.py   # Pillar 3: Key rotation linkability & revocation latency
│   ├── benchmark_cpu.py      # Pillar 4: CPU throughput & in-memory vs API latency
│   └── run_all.py            # Master evaluation pipeline orchestrator
├── src/                      # Source code modules
│   ├── simulator/            # Synthetic data generation and targeted fraud scenarios
│   ├── bank_local/           # Bank vault operations and local feature extraction
│   ├── token_service/        # Mock HSM pseudonymization & PSI comparative benchmark
│   ├── risk_service/         # Temporal graph engine, scoring model, API, and explainer
│   └── compliance/           # Vernacular notice engine, SLA tracker, and audit ledger
├── tests/                    # 159 automated pytest suites (unit, smoke, regression, e2e)
├── ui/                       # Streamlit multi-page review console
│   ├── app.py                # Dashboard entrypoint and navigation shell
│   ├── data_service.py       # Decoupled presentation data access layer
│   └── views/                # 4 core war-room views (Privacy, War-Room, Notices, Eval Lab)
├── scripts/                  # Developer utilities (e.g. check_links.py)
├── Dockerfile                # CPU-only slim Python 3.12 container specification
├── docker-compose.yml        # Multi-service container orchestration
├── Makefile                  # Build, test, lint, and run task automation
└── README.md                 # Project documentation entrypoint
```

---

## 6. Testing & Evaluation

### 6.1 Running Unit & Smoke Tests
```bash
# Run the complete test suite (159 tests)
make test
# Or manually:
# pytest tests/ -v

# Run UI smoke tests only
pytest tests/test_ui_smoke.py -v

# Run End-to-End lifecycle tests
pytest tests/test_e2e.py -v
```

### 6.2 Running the 4-Pillar Evaluation Suite
To execute the comprehensive evaluation suite and refresh metrics reports:
```bash
make eval
# Or manually:
# python3 eval/run_all.py
```

### 6.3 Verifying Documentation Links
```bash
make check-links
# Or manually:
# python3 scripts/check_links.py README.md docs/PRD.md docs/PROGRESS.md docs/DECISIONS.md docs/model_card.md docs/TRACEABILITY.md
```

---

## 7. Results Summary (Real Measured Benchmarks)

All numbers below cite exact figures from published reports in `docs/generated/`:

### 7.1 Pillar 1: Detection Performance on Chronological Test Split ($N = 7,973$)
*From [eval_report.md](docs/generated/eval_report.md) & [model_card.md](docs/model_card.md):*
* **ROC-AUC:** `0.5948` (95% CI: `0.5387 – 0.6485`)
* **PR-AUC:** `0.1882` (95% CI: `0.1283 – 0.2510`, a **9.6x lift** over base rate $0.0196$)
* **Priority Alert Precision ($p \ge 0.85$):** **`1.0000`** (100% precision on acute multi-hop dispersal mules)
* **Priority Alert Recall ($p \ge 0.85$):** `0.1026` (95% CI: `0.0584 – 0.1517`)
* **Review Band Precision ($p \ge 0.35$):** **`0.9048`** (90.5% precision for human nodal officer review)
* **Expected Calibration Error (ECE):** **`0.0153`** (1.53%, well below the statutory $0.0500$ ceiling via Platt Scaling $A=0.6508, B=-4.5256$)

### 7.2 Pillar 2: Proportionality, Citizen Protection & Fairness
*From [hard_negatives_report.md](docs/generated/hard_negatives_report.md) & [e2e_report.md](docs/generated/e2e_report.md):*
* **Durga Puja Kirana Merchants ($N = 433$):** **`0.00%` False Priority Alert Rate** during simulated $10\times$ festive sales surges ($M_{\text{local}} \ge 0.70$ provides mathematical invariance against surges).
* **Surgical Disputed Lien Arithmetic (Case `SYN-0042`):** Total balance ₹87,500 $\to$ Disputed lien ₹2,500 $\to$ **₹85,000 (97.14%) freely accessible** for citizen livelihood.
* **Student Tuition Fee Remittance:** Scored at default horizon yields $p = 0.0785$ (`NO_ELEVATED_ALERT`), but exhibits a known false-alert risk if scored at the exact millisecond of parental deposit (1 of 25 student pass-through accounts in this synthetic run; documented finding).

### 7.3 Pillar 3: Privacy Boundaries & Cryptographic Security
*From [psi_vs_hmac.md](docs/generated/psi_vs_hmac.md) & [threat_model.md](docs/threat_model.md):*
* **Cross-Epoch Token Collision:** **`0.0%`** across all key rotation intervals.
* **Dual-Key Overlap Window:** **`100.0%`** cross-window transaction linkability continuity during 24h sliding rotation.
* **Emergency Secret Key Revocation Latency ($p_{95}$):** **`0.683 ms`** instant tokenization cutoff.
* **Zero PII Leakage:** Exhaustive automated scan of central relay and audit databases verified zero raw account numbers, names, or balances.

### 7.4 Pillar 4: CPU-First Throughput & Latency Benchmarks
*From [cpu_benchmark_report.md](docs/generated/cpu_benchmark_report.md):*
* **Graph Ingestion Throughput:** **`228,948.6 edges/second`** at 50,000 edge load level (**22.9x** the NFR target of $\ge 10,000$ edges/s).
* **In-Memory Scoring Pipeline Latency (RAM only):**
  * $p_{50}$: **`0.123 ms`**
  * $p_{95}$: **`0.140 ms`** (Target $\le 5.0\text{ ms}$, **35x faster**)
  * $p_{99}$: **`0.159 ms`**
* **Complete End-to-End Service API Latency (Full Stack):**
  * Measured across HTTP routing, SQLite vault queries for $Z_{\text{dormancy}}/M_{\text{local}}$, graph traversal across 19,819 edges, model inference, provenance calculation, and audit database logging:
  * Warm $p_{50}$: **`123.4 ms`**
  * Warm $p_{95}$: **`172.1 ms`** (Well within the $\le 500\text{ ms}$ service SLA)
  * Cold Start: **`149.6 ms`**

---

## 8. Honest Limitations & Failure Modes

In adherence to scientific integrity and open documentation:

1. **Synthetic Data Prototype:** All training, evaluation, and scenario demonstrations execute on synthetic data generated via an AMLSim-inspired engine. Real-world commercial banking environments feature complex remittance patterns, seasonal quirks, and cross-border payment structures not captured here.
2. **Extreme $Z_{\text{dormancy}}$ Dependence & $V_p$ Zero Weight:**
   * In this version, $Z_{\text{dormancy}}$ is an unbounded linear z-score. On synthetic retail and student accounts with small 90-day volume variances ($\sigma = ₹94.74$ to $₹636.07$), sudden ₹5,00,000 layerings or ₹70,926 tuition remittances generate four-digit z-scores ($>1500\sigma$).
   * As proven in [zdormancy_clipping_analysis.md](docs/generated/zdormancy_clipping_analysis.md), **clipping $Z_{\text{dormancy}}$ to $[-10, 10]$ drops mule detection recall on the test split from 10.26% to 0.0%**, because the trained model's positive risk determination depends almost entirely on extreme dormancy spikes.
   * **$V_p$ Zero Weight finding:** The baseline logistic regression assigns weight 0.0 to $V_p$ (pass-through velocity; $w_{v_p} = 0.0000$ vs $w_{z_{\text{dormancy}}} = 0.4753$), so on this synthetic data detection is driven mainly by $Z_{\text{dormancy}}$; the dashboard still displays $V_p$ as an explanatory graph feature for officers (e.g. $V_p = 0.7635$ on Case `SYN-0042`), but it does not change the score in this model version (see [vp_weight_analysis.md](docs/generated/vp_weight_analysis.md)).
   * The score for the demo case SYN-0042 is driven by the dormancy feature, not by pass-through velocity; V_p is shown to officers as supporting evidence only (zero weight in this baseline model, see docs/model_card.md limitation 7). This is a property of this synthetic split and model version, not evidence of real-world performance.
   * All results are on synthetic data and are not evidence of real-world performance.
   * Recommended future work: log-compressed dormancy $Z_{\log}$, an interaction term ($V_p \times Z_{\log}$), account-age features, or a two-stage design with model retraining, recalibration, and re-evaluation. **None of it was validated.**
3. **Student Pass-Through Temporal Shock:** Rapid parental fee remittances ($<180\text{s}$ holding time) mimic exit mule velocity ($V_p$). While standard evaluation horizons score students safely ($p = 0.0785$), scoring at the exact millisecond of deposit creates a false-priority risk (1 of 25 student accounts in this synthetic run). Beneficiary nodal whitelisting (`nodal_whitelisted`) would reduce this risk, but requires empirical validation on real university account data.
4. **Mock HSM / Non-Certified Cryptography:** The cryptographic key management service is a Python software simulation (`hsm_mock.py`). It is **not** a hardware-certified FIPS 140-2/3 HSM. In production, physical tamper-resistant hardware security modules are mandatory.
5. **Residual Linkability & Pseudonymity:** Tokens are pseudonymous within an active epoch. While forward secrecy prevents cross-epoch deanonymization post-expiration, high-degree graph nodes within an epoch remain vulnerable to traffic analysis and topological fingerprinting.
6. **Calibration Status:** Probabilistic Platt calibration is verified empirically on synthetic splits ($ECE = 1.53\% \le 5.0\%$). However, under ADR-011, score status is designated `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` pending real-world validation.
7. **Legal & Linguistic Review Requirements:** Statutory citations (such as RBI Draft KYC Directions 2026 Annex III) are provided as reference and need legal review. Vernacular notice templates in Bengali and Hindi are machine-rendered prototypes requiring certified legal and native-speaker validation before production deployment.

---

## 9. Responsible-Use Statement

CHAKRA-DPI is developed as an academic and technological contribution to public cyber safety. It is intended solely to assist human investigators in identifying illicit financial flows and to protect vulnerable citizens from arbitrary financial exclusion.

* **Prohibition on Autonomous Enforcement:** This software must never be integrated with automated debit, lien, or account closure mechanisms. Human oversight is mandatory.
* **Protection of Civil Liberties:** In accordance with constitutional principles of proportionality and natural justice, individuals flagged by advisory risk signals must be afforded immediate notice and an accessible opportunity to present legitimate commercial or educational explanations prior to adverse administrative actions.
* **Dual-Use Safeguards:** The techniques demonstrated herein for graph velocity tracking must not be weaponized for unauthorized mass surveillance or demographic profiling.

---

## 10. Project Links & Traceability

* **Requirements Traceability Matrix:** [docs/TRACEABILITY.md](docs/TRACEABILITY.md)
* **Architectural Decisions Log:** [docs/DECISIONS.md](docs/DECISIONS.md)
* **Model Card:** [docs/model_card.md](docs/model_card.md)
* **Threat Model:** [docs/threat_model.md](docs/threat_model.md)
* **End-to-End System Integration Report:** [docs/generated/e2e_report.md](docs/generated/e2e_report.md)
* **CPU Latency & Throughput Benchmark Report:** [docs/generated/cpu_benchmark_report.md](docs/generated/cpu_benchmark_report.md)
* **Z_dormancy Clipping Analysis:** [docs/generated/zdormancy_clipping_analysis.md](docs/generated/zdormancy_clipping_analysis.md)
* **V_p Zero Weight Analysis:** [docs/generated/vp_weight_analysis.md](docs/generated/vp_weight_analysis.md)
* **Data Dictionary:** [docs/data_dictionary.md](docs/data_dictionary.md)
* **User Interface Guide:** [docs/ui_guide.md](docs/ui_guide.md)

---

## 11. License

This project is licensed under the [MIT License](LICENSE) - see the [LICENSE](LICENSE) file for details.
