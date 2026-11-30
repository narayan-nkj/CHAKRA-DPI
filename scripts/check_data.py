#!/usr/bin/env python3
"""Check whether required CHAKRA-DPI runtime data exists and is populated."""

import os
import sqlite3
import sys

def is_data_ready() -> bool:
    # 1. Ready marker
    if not os.path.exists("data/.bootstrap_ready"):
        return False

    # 2. Bank DBs
    for b in ["bank_a", "bank_b", "bank_c", "bank_d", "bank_e"]:
        path = f"data/banks/{b}.db"
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return False

    # 3. KMS DB
    if not os.path.exists("data/kms/hsm_mock.db") or os.path.getsize("data/kms/hsm_mock.db") == 0:
        return False

    # 4. Central Risk Relay DB and non-zero edges
    relay_db = "data/central/risk_relay.db"
    if not os.path.exists(relay_db) or os.path.getsize(relay_db) == 0:
        return False
    try:
        conn = sqlite3.connect(relay_db)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM pseudonymous_edges;")
        cnt = cur.fetchone()[0]
        conn.close()
        if cnt == 0:
            return False
    except Exception:
        return False

    # 5. Audit Compliance Ledger DB
    if not os.path.exists("data/audit/compliance_ledger.db") or os.path.getsize("data/audit/compliance_ledger.db") == 0:
        return False

    # 6. Trained Model file
    if not os.path.exists("data/models/baseline_lr.json") or os.path.getsize("data/models/baseline_lr.json") == 0:
        return False

    # 7. Splits
    if not os.path.exists("data/splits/manifest.json"):
        return False
    if not (os.path.exists("data/splits/train.csv") or os.path.exists("data/splits/train.parquet")):
        return False

    return True

if __name__ == "__main__":
    if is_data_ready():
        sys.exit(0)
    else:
        sys.exit(1)
