# Comprehensive PRD & Guardrail Drift Check Report

**Date:** 2026-11-24  
**Auditor:** Antigravity AI Engineering Assistant  
**Repository:** `CHAKRA-DPI`  
**Reference Documents:** [`docs/PRD.md`](../PRD.md), `CLAUDE.md`, [`docs/TRACEABILITY.md`](../TRACEABILITY.md), [`docs/DECISIONS.md`](../DECISIONS.md)  
**Execution Context:** Phase 19E (Guide Day 30 - Submission Readiness)

---

## 1. Executive Summary

This drift check compares the active codebase, data layer, API layer, and UI dashboards against all requirements specified in [`docs/PRD.md`](../PRD.md) and the constitutional boundaries defined in `CLAUDE.md`.

* **Overall Status:** **COMPLIANT** (Zero critical deviations, zero safety violations).
* **Requirements Implemented:** 100% of core Functional Requirements (FR-1 through FR-5) and Non-Functional Requirements (NFR-1 through NFR-5) are implemented and backed by 152 automated tests.
* **Constitutional Guardrails:** 100% compliant. Zero automated debit/lien/freeze routes exist; zero protected attributes exist in models; zero real PII is tracked; zero GPU dependencies exist.
* **Architectural & Model Deviations:** Disclosed and documented transparently (e.g., $V_p$ baseline zero weight, $Z_{\text{dormancy}}$ linear sensitivity, and synthetic-only validation).

---

## 2. PRD Functional Requirements (FR-1 to FR-5) Status

| PRD Section | Requirement Title | Status | Implementation Reference | Verification Evidence |
| :--- | :--- | :---: | :--- | :--- |
| **FR-1** | Bank-Local Data Ingestion & PII Vaulting | **IMPLEMENTED** | `src/bank_local/vault.py`<br>`src/token_service/hsm_mock.py` | Isolated SQLite databases (`vault_bank_*.db`); raw account numbers and balances never leave firewall; 256-bit HMAC tokenization with 24h rotating epochs. |
| **FR-2** | Pseudonymous Cross-Bank Edge Ingestion | **IMPLEMENTED** | `src/risk_service/api.py`<br>`src/token_service/pii_scanner.py` | Central relay ingests edges with log amounts and $\Delta t$; zero citizen PII; live PII scanner audits 1.19M cells with 0 leaks. |
| **FR-3** | Temporal Risk & Graph Scoring Engine | **IMPLEMENTED** | `src/risk_service/graph_engine.py`<br>`src/risk_service/baseline_model.py`<br>`src/risk_service/calibration.py` | Temporal directed multigraph; 4 core features ($V_p, Z_{\text{dormancy}}, M_{\text{local}}, H_{\text{out}}$); regularized logistic regression calibrated via Platt scaling (ECE: 0.22%). |
| **FR-4** | Nodal Officer Interactive War-Room | **IMPLEMENTED** | `ui/app.py`<br>`ui/views/view1_privacy.py`<br>`ui/views/view2_war_room.py` | 4 operational consoles; dual-pane privacy inspector; surgical proportional lien calculator (₹85k balance vs ₹2.5k lien); signed feature explainers. |
| **FR-5** | Vernacular Notice Engine & Cryptographic Ledger | **IMPLEMENTED** | `src/compliance/notice_engine.py`<br>`src/compliance/sla_tracker.py`<br>`src/compliance/audit_ledger.py` | Trilingual statutory notices (EN/BN/HI); 60-day cumulative SLA countdown (Day 20/30/60); tamper-evident SHA-256 Merkle hash chain. |

---

## 3. PRD Non-Functional Requirements (NFR) Status

| Metric / NFR | PRD Target | Measured Result | Status | Reference Report |
| :--- | :--- | :--- | :---: | :--- |
| **Ingestion Throughput** | $\ge 10,000$ edges/sec | **228,948 edges/sec** (50k load) | **EXCEEDED** | [`docs/generated/cpu_benchmark_report.md`](../generated/cpu_benchmark_report.md) |
| **Query Latency (p95)** | $\le 10.0$ ms | **0.160 ms** (p95 query) | **EXCEEDED** | [`docs/generated/cpu_benchmark_report.md`](../generated/cpu_benchmark_report.md) |
| **In-Memory Scoring Latency** | $\le 5.0$ ms | **0.140 ms** (p95 CPU) | **EXCEEDED** | [`docs/generated/cpu_benchmark_report.md`](../generated/cpu_benchmark_report.md) |
| **Full Service API Latency** | $\le 250.0$ ms | **172.1 ms** (warm p95 with SQLite I/O) | **MET** | [`docs/generated/cpu_benchmark_report.md`](../generated/cpu_benchmark_report.md) |
| **Emergency Revocation Latency** | $\le 100.0$ ms | **0.683 ms** (p95) | **EXCEEDED** | [`docs/generated/cpu_benchmark_report.md`](../generated/cpu_benchmark_report.md) |
| **Zero GPU Dependency** | Pure CPU banking server | **0 GPU dependencies** (No PyTorch/CUDA) | **MET** | `tests/test_cpu_benchmark.py` |
| **Calibration Error (ECE)** | $\le 5.0\%$ ECE | **0.22%** (Platt Scaled test split) | **MET** | [`docs/generated/calibration/calibration_metrics.json`](../generated/calibration/calibration_metrics.json) |
| **Festival False Positive Rate** | Zero false priority alerts | **0 / 433 (0.0%)** at 1x to 15x commercial surge | **MET** | [`docs/generated/evaluation/fairness_metrics.json`](../generated/evaluation/fairness_metrics.json) |

---

## 4. Constitutional Guardrail Audit

An automated audit was conducted on 2026-11-24 with the following results:

1. **No Automated Debit / Freeze / Lien Routes in API:**
   - Command: `git grep -E "@app\.(post|get|put|delete|patch).*freeze|@app\.(post|get|put|delete|patch).*debit|@app\.(post|get|put|delete|patch).*lien" src/`
   - Output: **0 occurrences**. (API exposes only `/ingest/edges`, `/score/{token}`, `/cases`, `/health`, `/version`).
2. **Zero Protected Demographic Attributes in Feature Space:**
   - Command: `git grep -i -E "gender|religion|caste|language|location" src/risk_service/ src/bank_local/`
   - Output: Verified blocklist strictly enforced in `explainer.py`; zero demographic features ingested.
3. **Zero Real-World PII in Code or Configuration:**
   - Verified zero Indian mobile phone patterns (`[6-9][0-9]{9}`), Aadhaar numbers (`\d{4} \d{4} \d{4}`), or PAN cards (`[A-Z]{5}\d{4}[A-Z]`).
4. **Zero GPU Dependencies:**
   - Verified zero `cuda`, `cupy`, `cudnn`, or accelerated GPU framework calls across all modules.
5. **Zero Hardcoded Production Credentials:**
   - Mock HSM uses deterministic demonstration seeds labeled `keys: deterministic demo keys (seed=42, not for production)`.
6. **No Unqualified Hype Buzzwords:**
   - Zero occurrences of "mathematical proof", "FIPS certified", "anonymous", or unverified "Calibrated" across documentation and user interface.
7. **Clean Version Control Index:**
   - Zero private artifacts (`.db`, `.env`, `.pdf`, `.zip`, `CLAUDE.md`, `ground_truth/`, internal guides) tracked in git index or git commit history.

---

## 5. Architectural Findings & Disclosed Limitations

1. **$V_p$ Weight Finding (Baseline Model):**
   - The baseline L2-regularized logistic regression assigns weight $w_{v_p} = 0.0000$ because 90.38% of mules in the training split had $V_p = 0.0$ at scoring time due to graph window eviction, while dormancy surge ($Z_{\text{dormancy}}$) provided strong linear separation ($w = 0.4753$).
   - *Status:* Disclosed across README, [`docs/model_card.md`](../model_card.md), [`docs/DECISIONS.md`](../DECISIONS.md), [`docs/generated/vp_weight_analysis.md`](../generated/vp_weight_analysis.md), and View 2 UI.
2. **Student Pass-Through False Alert Edge Case:**
   - Exactly 1 of 25 student pass-through accounts (4.0%) experienced a false alert risk under sudden semester fee transfers due to unbounded $Z_{\text{dormancy}}$ spike.
   - *Status:* Disclosed with proposed mitigations (log-compressed $Z_{\log}$, account age interaction terms) documented as unvalidated future work.
3. **Calibration Generality Limitation:**
   - Platt scaling achieves 0.22% ECE on synthetic test split, but calibration validity does not transfer to real banking data without re-fitting.
   - *Status:* Tagged with `CALIBRATED_UNVERIFIED_ADVISORY_ONLY` on all UI screens.
4. **Vernacular Notice Review Requirement:**
   - Bengali and Hindi notices use authentic script templates but require formal legal review and native-speaker vetting prior to real-world deployment.

---

## 6. Conclusion

The repository adheres strictly to its design contracts, PRD requirements, and ethical safety guardrails. No architectural drift or unpermitted modifications were detected. The project is fully ready for final documentation consolidation and submission packaging.
