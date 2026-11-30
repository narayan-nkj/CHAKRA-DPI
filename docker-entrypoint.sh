#!/usr/bin/env bash
set -e

echo "=== CHAKRA-DPI Container Initialization ==="

# Initialize data directory structure
mkdir -p data/banks data/kms data/central data/audit data/splits data/models docs/generated

BOOTSTRAP_MODE="${CHAKRA_BOOTSTRAP:-auto}"
LOCK_DIR="data/.bootstrap.lock"
READY_MARKER="data/.bootstrap_ready"

if [ "$BOOTSTRAP_MODE" = "skip" ]; then
    echo "[*] CHAKRA_BOOTSTRAP=skip: skipping data initialization."
elif [ "$BOOTSTRAP_MODE" = "force" ] || ! python3 scripts/check_data.py; then
    # Coordinate with atomic directory lock so API and UI don't bootstrap concurrently
    if mkdir "$LOCK_DIR" 2>/dev/null; then
        trap 'rm -rf "$LOCK_DIR"' EXIT INT TERM

        if [ "$BOOTSTRAP_MODE" = "force" ]; then
            echo "[*] CHAKRA_BOOTSTRAP=force: forcing fresh database bootstrap..."
            rm -f "$READY_MARKER"
            python3 src/init_dbs.py --reset
        else
            echo "[*] Data missing: bootstrapping synthetic demonstration environment..."
            # Create schema idempotently without wiping if partially existing
            python3 src/init_dbs.py
        fi

        echo "[*] [1/6] Generating synthetic multi-bank accounts and targeted scenarios (seed=42)..."
        python3 src/simulator/scenarios.py --seed 42

        echo "[*] [2/6] Running HSM token pipeline and ingesting pseudonymous edges..."
        python3 src/token_service/hsm_mock.py

        echo "[*] [3/6] Building chronological train/val/test dataset splits..."
        python3 src/risk_service/dataset.py

        echo "[*] [4/6] Training baseline model and fitting calibration..."
        python3 src/risk_service/baseline_model.py
        python3 src/risk_service/calibration.py

        echo "[*] [5/6] Generating evaluation reports for UI..."
        python3 eval/run_all.py

        echo "[*] [6/6] Seeding demo advisory cases (SYN-0042 & SYN-0042-INNOCENT)..."
        python3 scripts/seed_advisory_cases.py

        touch "$READY_MARKER"
        rm -rf "$LOCK_DIR"
        trap - EXIT INT TERM
        echo "[✔] Data present: bootstrapping complete."
    else
        # Another container acquired the lock; wait for bootstrap to complete
        echo "[*] Another container is bootstrapping data. Waiting for completion..."
        WAITED=0
        while [ ! -f "$READY_MARKER" ]; do
            sleep 2
            WAITED=$((WAITED + 2))
            if [ $WAITED -ge 180 ]; then
                echo "[-] Timeout waiting for peer container bootstrap after 180s"
                exit 1
            fi
        done
        echo "[✔] Bootstrap completed by peer container. Proceeding."
    fi
else
    echo "[✔] Data present: skipping bootstrap."
fi

# Execute passed container command
exec "$@"
