#!/usr/bin/env python3
"""Seed demo advisory cases (SYN-0042 and SYN-0042-INNOCENT) into risk_relay.db."""

import json
import sqlite3
import os
import sys

def seed_advisory_cases(db_path: str = "data/central/risk_relay.db") -> bool:
    if not os.path.exists(db_path):
        print(f"[-] Central database not found: {db_path}")
        return False

    # 1. Score Konnagar scam mule to create SYN-0042 dynamically with real model features
    try:
        from fastapi.testclient import TestClient
        from src.risk_service.api import app
        
        # Konnagar hop 2 mule token (seed=42)
        target_token = "fd3e89a0c32e407b3851990535a9afd73732be0b1c959cbf072275edf161d6dc"
        with TestClient(app) as client:
            resp = client.post(f"/score/{target_token}", json={"as_of_ts": "2026-11-18T14:20:00Z"})
            if resp.status_code == 200:
                print(f"[✔] Seeded Case {resp.json().get('case_id')} ({resp.json().get('score_band')})")
            else:
                print(f"[-] Scoring failed for {target_token}: {resp.status_code}")
    except Exception as exc:
        print(f"[-] Dynamic scoring failed: {exc}")

    # 2. Seed SYN-0042-INNOCENT
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
    INSERT OR REPLACE INTO advisory_cases
    (case_id, target_token, score_p, score_band, feature_values_json,
     feature_contributions_json, linked_tokens_json, participating_banks_count,
     total_banks_count, stale_feed_flag, model_version, feature_version, run_id, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, (
        "SYN-0042-INNOCENT",
        "80c6c936830f0220b8b3158d8c875bb6e2df1e031b457daf97c51541118caa24",
        0.0412,
        "NO_ELEVATED_ALERT",
        json.dumps({
            "v_p": 0.0,
            "h_out": 0.0,
            "h_in": 0.0,
            "z_dormancy": -0.12,
            "m_local": 0.94,
            "in_degree": 12,
            "out_degree": 2
        }),
        json.dumps({
            "v_p_pass_through_velocity": 0.0,
            "z_dormancy_spike": -0.05,
            "m_local_merchant_protection": -0.85
        }),
        json.dumps([
            {
                "token": "80c6c936830f0220b8b3158d8c875bb6e2df1e031b457daf97c51541118caa24",
                "is_target": True,
                "hop_distance": 0,
                "in_degree": 12,
                "out_degree": 2,
                "in_volume_inr": 87500.0,
                "out_volume_inr": 12000.0
            }
        ]),
        3,
        5,
        0,
        "1.0.0",
        "feature_v1_graph_2hop",
        "RUN-CHAKRA-DEMO-BOOTSTRAP",
        "2026-11-18T14:25:00Z"
    ))
    conn.commit()
    conn.close()
    print("[✔] Seeded Case SYN-0042-INNOCENT into advisory_cases")
    return True

if __name__ == "__main__":
    seed_advisory_cases()
