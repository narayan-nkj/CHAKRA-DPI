#!/usr/bin/env bash
# scripts/reset_demo.sh
# One-command reset to clean demo state for CHAKRA-DPI
# Usage: ./scripts/reset_demo.sh

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

PYTHON_BIN=".venv/bin/python"
if [ ! -f "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

echo "=== [1/6] Wiping and Re-initializing SQLite Databases ==="
PYTHONPATH=. "$PYTHON_BIN" src/init_dbs.py --reset

echo "=== [2/6] Generating Multi-Bank Accounts & Targeted Scenarios (seed=42) ==="
PYTHONPATH=. "$PYTHON_BIN" src/simulator/scenarios.py --seed 42

echo "=== [3/6] Running HSM Token Pipeline & Ingesting Pseudonymous Edges ==="
PYTHONPATH=. "$PYTHON_BIN" src/token_service/hsm_mock.py

echo "=== [4/6] Building Chronological Train/Val/Test Dataset Splits ==="
PYTHONPATH=. "$PYTHON_BIN" src/risk_service/dataset.py

echo "=== [5/6] Training Baseline Logistic Regression & Fitting Platt/Isotonic Calibration ==="
PYTHONPATH=. "$PYTHON_BIN" src/risk_service/baseline_model.py
PYTHONPATH=. "$PYTHON_BIN" src/risk_service/calibration.py

echo "=== [6/7] Executing 4-Pillar Evaluation Suite ==="
PYTHONPATH=. "$PYTHON_BIN" eval/run_all.py

echo "=== [7/7] Seeding Demo Advisory Cases (SYN-0042 & SYN-0042-INNOCENT) ==="
PYTHONPATH=. "$PYTHON_BIN" scripts/seed_advisory_cases.py

echo "=== [✔] Demo State Reset Complete and Fresh ==="
