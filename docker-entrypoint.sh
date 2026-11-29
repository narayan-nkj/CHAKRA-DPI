#!/usr/bin/env bash
set -e

echo "=== CHAKRA-DPI Container Initialization ==="

# Initialize data directory structure if not present
mkdir -p data/banks data/kms data/central data/audit data/splits data/models

# Check if bank databases exist in the volume; if not, initialize databases and generate data
if [ ! -f "data/banks/bank_a.db" ]; then
    echo "[*] First-start detected: Initializing SQLite databases..."
    python src/init_dbs.py

    echo "[*] Generating synthetic multi-bank accounts and scenario transactions..."
    python src/simulator/scenarios.py

    echo "[*] Ingesting pseudonymous edges across privacy boundary..."
    python src/token_service/hsm_mock.py

    echo "[*] Generating dataset splits..."
    python src/risk_service/dataset.py

    echo "[✔] First-start initialization complete."
else
    echo "[✔] Existing databases detected in data/ volume. Skipping initialization."
fi

# Ensure splits exist in container volume if missing
if [ ! -f "data/splits/train.csv" ] || [ ! -f "data/splits/train.parquet" ]; then
    echo "[*] Dataset splits missing: generating splits..."
    python src/risk_service/dataset.py
fi

# Execute the passed container command
exec "$@"
