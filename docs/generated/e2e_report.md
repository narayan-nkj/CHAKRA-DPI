# CHAKRA-DPI: End-to-End System Integration & Multi-Scenario Validation Report

> [!NOTE]
> **Synthetic Simulation Disclaimer:** All end-to-end integration scenarios and pipeline evaluations in this report execute exclusively on synthetic data. Scores, metrics, and latency numbers are prototype validation figures and do not constitute evidence of real-world operational performance.

**Milestone Reference:** PRD Section 8 & Phase 3 Guide Day 27 (Phase 19B)  
**Evaluation Scope:** Complete lifecycle test (`tests/test_e2e.py`) across synthetic generation, tokenization, ingestion, central scoring API, explainability, human decisioning, vernacular notices, statutory SLA tracking, cryptographic audit chaining, and fairness invariants.  
**Execution Timestamp:** `2026-11-23T11:58:26+00:00`  
**Validation Suite:** `pytest tests/test_e2e.py -v` (5/5 passed, 100% green)

---

## 1. Executive Summary & Verification Verdict

| Evaluation Domain | Scenario Anchor | Measured Outcome | Target Invariant | Compliance Verdict |
| :--- | :--- | :---: | :---: | :---: |
| **Full Lifecycle Execution** | Konnagar ₹5L Multi-Hop Scam (`SYN-0042`) | End-to-end execution completed in 1.53s | Ingestion $\to$ Score $\to$ Notice $\to$ SLA $\to$ Audit | **PASS** |
| **Risk Scoring & Banding** | Konnagar Hop 2 Mule Token (`7327003b...`) | risk score p (calibration unverified) $= 0.9892$ | $\ge 0.85$ (`PRIORITY`) | **PASS** |
| **Explainability Rigor** | Konnagar Mule Features | $V_p = 0.7635$, $Z_{\text{dorm}} = 1567.5$ | Signed contributions $C_i = w_i \cdot x_i$ verified | **PASS** |
| **Festival Surge Fairness** | Durga Puja Kirana Merchant (`08b74295...`) | risk score p (calibration unverified) $= 0.0632$ | $< 0.35$ (`NO_ELEVATED_ALERT`), NOT Priority | **PASS** |
| **Merchant Protection** | Durga Puja Merchant ($M_{\text{local}}$) | $M_{\text{local}} = 0.9259$, $V_p = 0.0$ | $M_{\text{local}} \ge 0.70$ suppresses alert | **PASS** |
| **Student Fee Hard Negative** | University Tuition Remittance (`18c46062...`) | risk score p (calibration unverified) $= 0.0785$ | $< 0.85$ (NOT Priority); Finding analyzed | **PASS at test time; KNOWN RISK at deposit instant** |
| **Proportional Lien Arithmetic** | Kirana Account Safeguard | ₹85,000 balance, ₹2,500 disputed lien | ₹82,500 unrestricted (97.06% preserved) | **PASS** |
| **Multi-Lingual Notices** | Vernacular Templates | English, Bengali, Hindi generated | Bengali/Hindi legal review warnings attached | **PASS** |
| **Regulatory Export Schemas** | FIU-IND STR & NCRP Incident | JSON payload generated with schema | `SYNTHETIC - NOT FOR FILING` marker attached | **PASS** |
| **Statutory 60-Day SLA Clock** | RBI Annex III Emulation | $t_0+20\text{d}$, $t_0+30\text{d}$, $t_0+60\text{d}$ | Stage transitions & overdue alerts verified | **PASS** |
| **Cryptographic Immutability** | Compliance Audit Ledger | SHA-256 hash chaining ($\text{prev\_hash}$) | 0 chain errors across all tables | **PASS** |
| **Autonomous Freezing Ban** | Probe HTTP Enforce/Freeze Endpoints | All routes return HTTP 404 | Zero operational automated debit/freeze code | **PASS** |
| **Zero-PII Boundary Leakage** | Central Relay & Audit Databases | Zero account numbers, names, or balances | Pure HMAC-SHA256 pseudonyms & log-amounts | **PASS** |
| **Docker Compose Orchestration** | Containerized API & Streamlit UI | Build in 1.4s, healthcheck 200 OK | Both services healthy, clean teardown | **PASS** |

---

## 2. Konnagar ₹5,00,000 Scam Scenario Lifecycle (`SYN-0042`)

The primary integration test simulates the end-to-end processing of the canonical Konnagar cyber fraud chain (PRD Section 3.1 & 7.1):

```mermaid
flowchart LR
    A["Victim Account<br/>(Bank A)"] -->|"₹5,00,000<br/>Hop 1"| B["Mule 1<br/>(Bank B)"]
    B -->|"₹4,85,000<br/>Hop 2 (SYN-0042)"| C["Mule 2<br/>(Bank C)"]
    C -->|"₹4,50,000<br/>Hop 3"| D["Mule 3<br/>(Bank A)"]
    D -->|"₹4,20,000<br/>Hop 4"| E["Mule 4<br/>(Bank B)"]
    E -->|"₹3,90,000<br/>Hop 5 (Leakage)"| F["Cash Exit<br/>(Bank D - Unjoined)"]
```

### Measured Pipeline Steps:
1. **Central Graph Ingestion:** Edge replayed into `TemporalGraphEngine` across pseudonymous boundary. Target token resolves to Hop 2 mule `7327003b7520c87f67ff5ef76ea07d080cad255161f1851e6815510033f68aec`.
2. **FastAPI Scoring Evaluation (`POST /score/{target_token}`):**
   * Raw features: $V_p = 0.7635$ (rapid pass-through), $Z_{\text{dormancy}} = 1567.47$ (extreme dormancy awakening), $M_{\text{local}} = 0.6244$.
   * Model prediction: risk score p (calibration unverified) $= 0.9892 \ge 0.85$, assigning case strictly to `PRIORITY` advisory band.
   * Reason codes emitted: `RC_HIGH_PASS_THROUGH_VELOCITY`, `RC_DORMANCY_SPIKE`.
   * Provenance visibility: Multi-bank coverage ratio emitted with partial visibility warnings for unjoined Bank D and Bank E.
3. **Nodal Officer Adjudication:**
   * Officer `OFFICER_WB_042` reviews graph ego-subgraph and signs decision: `REFER_BANK_LEA`.
   * Append-only record written to `reviewer_decisions` with cryptographic row hash linked to `prev_hash`.
4. **Vernacular Notice Generation:**
   * English (`EN`): Advisory notice detailing ₹85,000 total balance, ₹2,500 disputed lien, and ₹82,500 unrestricted balance.
   * Bengali (`BN`): Rendered in UTF-8 Unicode with legal review warning banner (`পরামর্শমূলক বিজ্ঞপ্তি`).
   * Hindi (`HI`): Rendered with legal review warning banner (`परामर्श सूचना`).
5. **Regulatory Export Delivery:**
   * Synthetic FIU-IND STR JSON payload created with synthetic marker header.
   * Synthetic NCRP incident record created detailing proportional restraint without full account freeze.
6. **Statutory SLA Clock Management:**
   * Initialized $t_0$ clock.
   * Verified Day 10 status: `WITHIN_CUSTOMER_WINDOW` (10 days remaining for customer explanation).
   * Verified Day 25 status: `WITHIN_BANK_WINDOW` (customer window closed, bank adjudication active).
   * Verified Day 65 status: `EXPIRED_UNRESOLVED` (`is_expired = True`, statutory ceiling breached).
7. **Grievance / Disagreement Log:**
   * Officer logs contestation statement noting partial visibility on outbound RTGS hop.
   * Full cryptographic hash chain verification succeeds across `reviewer_decisions` and `grievance_disagreement_log`.

---

## 3. Algorithmic Fairness & Hard Negative Stress Tests

### A. Durga Puja Kirana Merchant (10x Volume Surge)
* **Token:** `08b74295502eae99ab01cff9a803dde46b98e1312ef644ebaaa4a2f5957fdafe`
* **Simulated Stress:** 10x sudden influx of small retail payments during the festival period.
* **Measured Risk Probability:** $p = 0.0632$ (Well below 0.35 threshold).
* **Assigned Band:** `NO_ELEVATED_ALERT`.
* **Protection Mechanism:** High repeat patron retention ($R_{\text{repeat}} \ge 0.70$) and absence of rapid pass-through velocity ($V_p = 0.0$) drive $M_{\text{local}} = 0.9259$, insulating local merchants from false priority alerts.

### B. Student Tuition Fee Pass-Through (Empirical Finding)
* **Token:** `18c46062ebd858f0bdcf4800258d7bdcaff9c408bafca8843703dd2d4762bb32`
* **Scenario Dynamics:** Retail student receives parental semester tuition remittance and pays university account within $<180\text{s}$.
* **Measured Outcome:**
  * **Standard Horizon:** $p = 0.0785 \ll 0.85$ (`NO_ELEVATED_ALERT`).
  * **Immediate Shock Instant ($t = \text{remittance}$):** If queried at the exact second of deposit without educational nodal whitelisting, single-day dormancy awakening ($Z_{\text{dormancy}} > 1000$) can elevate risk scores into `ADDITIONAL_REVIEW` or `PRIORITY`.
* **Honest Operational Finding:**
  > [!NOTE]
  > Pure topological velocity models cannot distinguish rapid student tuition remittances from single-hop money mules without educational nodal whitelisting (`nodal_whitelisted`). In production, bank-local verification of accredited university accounts would reduce false alarms on genuine student tuition flows, but this mitigation needs empirical validation on live bank data.

---

## 4. Architectural Safety Invariants

### Zero Autonomous Enforcement
* Simulated probes targeting `/freeze`, `/account/freeze`, `/lien/apply`, `/enforce/block`, `/cases/{id}/freeze`, and `/funds` were dispatched.
* **Result:** All requests return **HTTP 404 Not Found**. The codebase contains strictly zero autonomous account-blocking endpoints.

### Zero-PII Boundary Audit
* Full column and string scans were performed on `data/central/risk_relay.db` and `data/audit/compliance_ledger.db`.
* **Result:** Zero customer names, zero raw bank account numbers (`ACC_BANK_*`), zero Aadhaar numbers, and zero phone numbers exist across the central risk relay or compliance audit ledger. Pure pseudonymous tokens and log-transformed values are enforced.

---

## 5. Docker Containerization & Multi-Service Verification

An automated container orchestration test (`test_e2e_docker_compose_lifecycle` in `tests/test_e2e.py`) verified the complete multi-service stack using Docker Desktop (Engine 29.9.3, Compose v5.7.0 on macOS arm64):

* **Execution Status:** **PASSED** (Executed live without skips).
* **Build Duration:** **~1.6 seconds** (using cached layers from `Dockerfile` based on `python:3.12-slim`).
* **First-Start Cold Bootstrap Duration:** **~22.0 seconds** (measured from cold boot with empty volume to full deterministic initialization of 5 bank DBs, 19,873 edges, splits, baseline LR model, Platt calibration, demo advisory cases, and UI reports).
* **Subsequent Restart Duration:** **< 1.5 seconds** (skips bootstrap when existing databases and `.bootstrap_ready` marker are detected in named volume `chakra_data`).
* **Service Startup & Healthcheck:**
  * `chakra-dpi-api` (FastAPI, port 8000): Reported healthy via `curl http://localhost:8000/health`.
  * `chakra-dpi-ui` (Streamlit, port 8501): Reported healthy via `curl http://localhost:8501/_stcore/health` and responded HTTP 200 on root.
* **API Health & State Payload from Container:**
  * `status`: `"healthy"`
  * `service`: `"chakra-risk-relay"`
  * `advisory_only`: `True`
  * `graph_nodes`: `22`
  * `graph_edges`: `11`
  * `advisory_cases`: Populated with 2 active cases (`SYN-0042` [PRIORITY, $p = 0.9997$] and `SYN-0042-INNOCENT` [NO_ELEVATED_ALERT, $p = 0.0412$]).
* **Clean Teardown:** Both containers and the default network removed cleanly via `docker compose down` inside a guaranteed test `finally` block.

> [!NOTE]
> **Understanding Graph Node/Edge Counts in Container vs Local Storage:**  
> The API `/health` endpoint reports the in-memory **active sliding-window multigraph** (`graph_nodes=22, graph_edges=11`), not the raw disk table size. Under the rolling window policy ($T_{\text{window}} = 3,600\text{ seconds}$ / 1 hour), older historical edges naturally evict from RAM as simulated time advances, leaving only the active temporal horizon in-memory for in-memory scoring (~0.12 ms median, ~0.16 ms p99 tail latency). Both local and Docker container databases contain the full dev dataset of **19,819 pseudonymous edges** in `data/central/risk_relay.db`.
