# CHAKRA-DPI

**Cross-Bank Fraud Velocity & Citizen Protection Infrastructure**  
*Seva First Innovation Challenge (SFIC) 2026 – Eastern Region (Junior / Undergraduate)*  
**Application ID:** `SFIC-WB-3789`  
**Theme:** Disaster Management & Community Safety (Community Cyber Safety)  

---

## 1. Quick Start & Virtual Environment Setup

### 1.1 Prerequisites
* Python 3.12 (standard) or Python 3.11+
* Standard multi-core CPU (No GPU required)

### 1.2 Virtual Environment Initialization
```bash
# 1. Clone repository and navigate to root
cd CHAKRA-DPI

# 2. Setup virtual environment and dependencies (Python 3.12)
make setup

# Or manually:
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 3. Initialize the 4 physically isolated SQLite databases
make init-db
# Or directly:
python3 src/init_dbs.py
```

### 1.3 Makefile Automation Targets
* `make setup` : Create virtualenv and install dependencies
* `make init-db` : Instantiate all 4 SQLite databases
* `make init-db-reset` : Delete and recreate all SQLite databases
* `make test` : Execute automated pytest suite
* `make check-links` : Verify markdown relative links across documentation
* `make run-api` : Launch Central Risk Relay FastAPI service (port 8000)
* `make run-ui` : Launch Streamlit Nodal Officer Review Dashboard (port 8501)
* `make docker-build` : Build CPU-only Docker container images
* `make docker-up` : Spin up API and Streamlit UI via Docker Compose with healthchecks
* `make docker-down` : Stop and remove Docker Compose containers and networks
* `make eval` : Execute 4-Pillar Evaluation Suite
* `make clean` : Remove caches, temporary files, and pytest artifacts

---

## 2. Run the Dashboard

To start the interactive Nodal Officer War-Room Dashboard on port 8501:
```bash
./run_ui.sh
# Or via Makefile target:
make run-ui
# Or directly via streamlit (no PYTHONPATH required):
streamlit run ui/app.py
```
Then open http://localhost:8501 in your browser.

The dashboard can operate in two modes:

### 2.1 Standalone Mode (Direct SQLite / Single-Command Demo)
Ideal for local demonstrations, evaluations, and offline laptop reviews without running a central server. Simply run `./run_ui.sh` or `make run-ui` and open http://localhost:8501.

### 2.2 Connected Service Mode (FastAPI + Streamlit)
Simulates a multi-institution deployment where the central relay service runs independently:
```bash
# Terminal 1: Launch FastAPI Central Risk & Temporal Graph Service (port 8000)
make run-api
# (Or: uvicorn src.risk_service.api:app --host 0.0.0.0 --port 8000)

# Terminal 2: Launch Streamlit Dashboard (port 8501)
make run-ui
```
In the sidebar, switch **Operating Architecture** to `FastAPI Central Service`. Open http://localhost:8501.

### 2.3 Docker Containerized Mode (API + UI Services)
To run the full stack containerized with automated first-start database initialization and synthetic scenario ingestion into a persistent volume:
```bash
# Build and start services in the background
make docker-up
# Or directly:
docker compose up -d

# Verify health status
curl http://localhost:8000/health
curl http://localhost:8501/_stcore/health

# Open dashboard
# http://localhost:8501

# Stop containers
make docker-down
# Or directly:
docker compose down
```

### 2.4 Automated UI Smoke Testing
Smoke-test all war-room views and interactive controls via `streamlit.testing.v1.AppTest`:
```bash
pytest tests/test_ui_smoke.py -v
```
Detailed instructions and a screenshot capture checklist are documented in [`docs/ui_guide.md`](docs/ui_guide.md).

---

## 3. Architecture & Documentation
* [`docs/PRD.md`](docs/PRD.md): Technical requirements and system architecture (Single Source of Truth; WHAT & WHY).
* [`docs/PROGRESS.md`](docs/PROGRESS.md): Master Phase and milestone progress tracker (Sequencing & Roadmap).
* [`docs/DECISIONS.md`](docs/DECISIONS.md): Architecture Decision Records (ADR) and conflict log.
* [`docs/data_dictionary.md`](docs/data_dictionary.md): Comprehensive schema & privacy boundary matrix.
* [`docs/ui_guide.md`](docs/ui_guide.md): Nodal officer dashboard guide and screenshot capture checklist.
* [`docs/model_card.md`](docs/model_card.md): Statistical model card, explainability, and governance boundaries.
* [`CLAUDE.md`](CLAUDE.md): Local project guidelines and operating standards (local only).

---

## 4. Honest Prototype Scope & Limitations
1. **Synthetic Data Prototype:** Evaluated exclusively on synthetic data (AMLSim multi-bank graph); scores and performance benchmarks are not evidence of real-world operational performance.
2. **Advisory Role Only:** The system generates risk scores (calibration unverified, status `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`) for human nodal officer review. There are strictly zero autonomous fund freezing or lien placement routes in the codebase.
3. **Student Tuition Pass-Through Risk:** Rapid tuition pass-through payments ($<180\text{s}$) exhibit graph pass-through velocity similar to mules. At the exact instant of the parental deposit shock, dormancy spike features ($Z_{\text{dormancy}} > 1000$) can elevate scores. While beneficiary whitelisting (`nodal_whitelisted`) would reduce false alerts, it requires empirical validation on real banking feeds.
