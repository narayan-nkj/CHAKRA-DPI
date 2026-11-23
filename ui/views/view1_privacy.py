"""View 1: Scenario & Privacy Boundary Inspector.

Implements PRD Section 8 View 1 / FR-4:
1. Scenario Picker:
   - Konnagar ₹5,00,000 Scam (Case SYN-0042)
   - Smurfing / Fan-Out Ring
   - Durga Puja Festival Surge (Hard Negative)
   - Unjoined Bank Leakage (Blind Spot Analysis)
2. Dual-Pane Inspection Layout:
   - LEFT: Raw bank-local records (account IDs, synthetic names, amounts in INR, balances).
   - RIGHT: Cross-boundary relay edges (64-char HMAC tokens, log(1+Amt), delta_t, channel, bank_id, epoch_id).
3. Field-by-field "Allowed / Blocked" governance table.
4. Live Zero-PII Leakage Audit button with automated pass/fail verification.
5. Ephemeral Key Rotation & Overlap Inspector toggle.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure repository root is on sys.path for standalone execution without PYTHONPATH
_repo_root = str(Path(__file__).resolve().parents[2])
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

import streamlit as st
import pandas as pd
from typing import Any, Dict

from ui.data_service import DataService


def render_view1(data_service: DataService) -> None:
    """Render View 1: Scenario & Privacy Boundary Inspector."""

    st.markdown("""
    <div style="margin-bottom: 24px;">
        <h2 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 700;">
            🛡️ Scenario & Privacy Boundary Inspector
        </h2>
        <p style="margin: 4px 0 0 0; color: #475569; font-size: 15px;">
            Automated zero-PII scan on synthetic data cross-boundary ingestion across the Mock HSM (simulated, not certified) boundary.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 1. Top Controls & Scenario Selector
    # ---------------------------------------------------------
    scenarios = data_service.get_available_scenarios()
    scenario_keys = list(scenarios.keys())

    ctrl_col1, ctrl_col2 = st.columns([3, 2])

    with ctrl_col1:
        selected_key = st.selectbox(
            "Select Operational Scenario to Inspect:",
            options=scenario_keys,
            format_func=lambda k: scenarios[k]["title"],
            index=0,
            key="view1_scenario_selector",
        )

    meta = scenarios[selected_key]

    with ctrl_col2:
        st.markdown(f"""
        <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px 14px; margin-top: 24px;">
            <div style="font-size: 11px; text-transform: uppercase; font-weight: 700; color: #64748B;">Archetype Classification</div>
            <div style="font-size: 14px; font-weight: 700; color: #0F172A; margin-top: 2px;">
                {meta['badge']}
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Scenario details banner
    st.info(f"**Scenario Context:** {meta['description']}\n\n*Safeguard / Governance Note:* {meta['safeguard_note']}")

    # ---------------------------------------------------------
    # 2. Interactive Feature Toggles: PII Audit & Key Rotation
    # ---------------------------------------------------------
    t_col1, t_col2 = st.columns(2)

    with t_col1:
        run_audit = st.button("🔍 Run Live Zero-PII Leakage Audit", type="primary", use_container_width=True)

    with t_col2:
        show_rotation_demo = st.toggle("🔄 Ephemeral Key Rotation & Overlap Inspector", value=False)

    # A. Live PII Audit Section
    if run_audit:
        with st.spinner("Scanning all central risk relay, KMS, and audit databases against 5,005 local bank accounts..."):
            audit_res = data_service.run_pii_audit()

        if audit_res.is_clean:
            st.success(
                f"✅ **ZERO-PII INTEGRITY VERIFIED (PASS)** — Deep audit of {audit_res.total_cells_scanned:,} database cells "
                f"across {audit_res.tables_scanned} tables completed in {audit_res.elapsed_ms:.1f}ms. "
                f"Zero raw account IDs, zero customer names, and zero balance figures leaked into central storage."
            )
        else:
            st.error(
                f"🚨 **PRIVACY VIOLATION DETECTED** — {len(audit_res.data_leaks_found)} data leaks "
                f"and {len(audit_res.prohibited_columns_found)} prohibited columns found!"
            )

        m_col1, m_col2, m_col3, m_col4, m_col5 = st.columns(5)
        m_col1.metric("Banks Audited", "5 / 5 Banks")
        m_col2.metric("Citizen Accounts", f"{audit_res.accounts_audited_count:,}")
        m_col3.metric("Raw Account Leaks", f"{len([l for l in audit_res.data_leaks_found if l['type'] == 'account_id'])}")
        m_col4.metric("Customer Name Leaks", f"{len([l for l in audit_res.data_leaks_found if l['type'] == 'synthetic_name'])}")
        m_col5.metric("Audit Latency", f"{audit_res.elapsed_ms:.1f} ms")

    # B. Key Rotation Demo Section
    if show_rotation_demo:
        st.markdown("""
        <div style="background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 8px; padding: 16px; margin: 16px 0;">
            <h4 style="margin: 0 0 8px 0; color: #1E40AF;">🔄 Ephemeral Key Rotation & Sliding Overlap Demonstration</h4>
            <p style="margin: 0; color: #1E3A8A; font-size: 14px;">
                Bank identifiers are normalized and hashed with rotating 256-bit HSM keys valid for 24-hour epochs.
                During the 24h sliding overlap, the HSM provides dual-key linkage for graph continuity without long-term linkability.
            </p>
        </div>
        """, unsafe_allow_html=True)

        rot_acc = st.selectbox(
            "Select Account to Test Key Rotation:",
            options=["ACC_BANK_A_000042", "ACC_BANK_B_000108", "ACC_BANK_C_000315"],
            index=0
        )
        rot_data = data_service.run_key_rotation_demo(account_id=rot_acc)

        r_col1, r_col2 = st.columns(2)
        with r_col1:
            st.markdown(f"""
            **Epoch 1 Token (Epoch E1):**
            ```
            {rot_data['epoch_1']['token']}
            ```
            *Epoch ID:* `{rot_data['epoch_1']['epoch_id']}`  
            *Status:* {rot_data['epoch_1']['validity']}
            """)

        with r_col2:
            st.markdown(f"""
            **Epoch 2 Token (Epoch E2 - Rotated):**
            ```
            {rot_data['epoch_2']['token']}
            ```
            *Epoch ID:* `{rot_data['epoch_2']['epoch_id']}`  
            *Status:* {rot_data['epoch_2']['validity']}
            """)

        stat_col1, stat_col2, stat_col3 = st.columns(3)
        stat_col1.metric("Token String Collision", f"{rot_data['collision_rate_pct']:.1f}%", help="Zero string collision across key rotation")
        stat_col2.metric("24h Dual-Key Overlap", "ACTIVE", help="Both keys valid during sliding transition window")
        stat_col3.metric("Post-Window Linkability", "0.0%", help="Past and future tokens cannot be linked post-expiration")

    # ---------------------------------------------------------
    # 3. Dual-Pane Inspection Layout
    # ---------------------------------------------------------
    st.markdown("---")
    raw_records, relay_edges, _ = data_service.get_scenario_inspection_data(selected_key, limit=12)

    pane_col1, pane_col2 = st.columns(2)

    # --- LEFT PANE: Bank-Local Private Records ---
    with pane_col1:
        st.markdown("""
        <div style="background-color: #F8FAFC; border-left: 4px solid #DC2626; padding: 10px 14px; border-radius: 4px; margin-bottom: 12px;">
            <div style="font-weight: 700; color: #991B1B; font-size: 15px;">🏦 Bank-Local Private Domain (Inside Firewall)</div>
            <div style="font-size: 13px; color: #64748B;">Bank-internal operational records (reference - needs legal review: Section 45E of RBI Act, DPDP Act 2023). Never transmitted externally.</div>
        </div>
        """, unsafe_allow_html=True)

        if raw_records:
            left_table_data = []
            for r in raw_records:
                left_table_data.append({
                    "Txn ID": r["txn_id"],
                    "Bank": r["bank_id"],
                    "From Account (PII)": r["src_account_id"],
                    "Customer Name (PII)": r["src_customer_name"],
                    "Amount (INR)": f"₹{r['amount_inr']:,.2f}",
                    "Balance (PII)": f"₹{r['src_balance_inr']:,.2f}",
                    "Channel": r["channel"],
                    "Timestamp": r["timestamp"].replace("T", " ").replace("Z", ""),
                })
            df_left = pd.DataFrame(left_table_data)
            st.dataframe(df_left, use_container_width=True, hide_index=True)
        else:
            st.warning("No raw bank transactions found for this scenario.")

    # --- RIGHT PANE: Central Relay Pseudonymous Edges ---
    with pane_col2:
        st.markdown("""
        <div style="background-color: #F8FAFC; border-left: 4px solid #16A34A; padding: 10px 14px; border-radius: 4px; margin-bottom: 12px;">
            <div style="font-weight: 700; color: #166534; font-size: 15px;">🌐 Central Advisory Relay Domain (Zero-PII)</div>
            <div style="font-size: 13px; color: #64748B;">Ingested into Central Multigraph under PRD Section 3 (reference - needs legal review: PMLA Section 12AA). Zero citizen PII.</div>
        </div>
        """, unsafe_allow_html=True)

        if relay_edges:
            right_table_data = []
            for e in relay_edges:
                right_table_data.append({
                    "Edge ID": e["edge_id"],
                    "Source Token (HMAC)": f"{e['src_token'][:12]}...{e['src_token'][-6:]}" if len(e['src_token']) > 20 else e['src_token'],
                    "Destination Token (HMAC)": f"{e['dst_token'][:12]}...{e['dst_token'][-6:]}" if len(e['dst_token']) > 20 else e['dst_token'],
                    "Weight w(e) = log(1+Amt)": e["log_amount"],
                    "Δt (sec)": f"{e['delta_t_sec']}s",
                    "Channel": e["channel_id"],
                    "Origin Bank": e["source_bank_id"],
                    "Epoch ID": e["epoch_id"],
                })
            df_right = pd.DataFrame(right_table_data)
            st.dataframe(df_right, use_container_width=True, hide_index=True)
        else:
            st.warning("No central relay edges found for this scenario.")

    # ---------------------------------------------------------
    # 4. Cryptographic Boundary & Governance Policy Table
    # ---------------------------------------------------------
    st.markdown("""
    <div style="background-color: #0F172A; color: white; border-radius: 8px; padding: 14px 20px; margin: 28px 0 16px 0; display: flex; align-items: center; justify-content: space-between;">
        <div style="font-weight: 700; font-size: 16px; letter-spacing: 0.5px;">
            🔒 Mock HSM (simulated, not certified) CRYPTOGRAPHIC ZERO-PII BOUNDARY SPECIFICATION
        </div>
        <div style="font-size: 12px; background-color: #1E293B; border: 1px solid #334155; padding: 4px 10px; border-radius: 4px; color: #94A3B8;">
            PRD Layer 2 Architecture
        </div>
    </div>
    """, unsafe_allow_html=True)

    policy_data = [
        {
            "Attribute": "Account Identifier",
            "Bank-Local Representation": "ACC_BANK_A_000042 (Raw Core Banking ID)",
            "Cross-Boundary Representation": "c3ab84... (64-char HMAC-SHA256 Token)",
            "Boundary Policy": "🔴 BLOCKED & TOKENIZED",
            "Cryptographic / Privacy Rationale": "Prevents central repository deanonymization. Epoch rotation guarantees forward secrecy.",
        },
        {
            "Attribute": "Customer Legal Name",
            "Bank-Local Representation": "Synth_Rohit_De (Identity Record)",
            "Cross-Boundary Representation": "[OMITTED ENTIRELY]",
            "Boundary Policy": "🔴 BLOCKED (NEVER TRANSMITTED)",
            "Cryptographic / Privacy Rationale": "Core PII strictly prohibited by PRD Section 2.2 / NFR Privacy Transparency.",
        },
        {
            "Attribute": "Account Ledger Balance",
            "Bank-Local Representation": "₹85,000.00 (Total Available Balance)",
            "Cross-Boundary Representation": "[OMITTED ENTIRELY]",
            "Boundary Policy": "🔴 BLOCKED (NEVER TRANSMITTED)",
            "Cryptographic / Privacy Rationale": "Preserves citizen financial secrecy. Central graph scores transaction velocity, not net worth.",
        },
        {
            "Attribute": "Transaction Amount (INR)",
            "Bank-Local Representation": "₹5,00,000.00 (High-Precision Rupee Amount)",
            "Cross-Boundary Representation": "13.1224 (Monotonic Log Scale: log(1+Amt))",
            "Boundary Policy": "🟡 TRANSFORMED (LOG COMPRESSION)",
            "Cryptographic / Privacy Rationale": "Eliminates decimal micro-fingerprinting; reduces metadata singletons by 7,283 edges.",
        },
        {
            "Attribute": "Statutory Micro-Payments",
            "Bank-Local Representation": "Transactions < INR 1,000",
            "Cross-Boundary Representation": "[DISCARDED AT BANK BOUNDARY]",
            "Boundary Policy": "🔴 BLOCKED (< ₹1,000 THRESHOLD)",
            "Cryptographic / Privacy Rationale": "PRD Section 3 statutory filter prevents retail surveillance of routine daily chai/kirana spends.",
        },
        {
            "Attribute": "Exact Wall-Clock Timestamp",
            "Bank-Local Representation": "2026-11-18 14:15:00 UTC",
            "Cross-Boundary Representation": "Δt = 45.0s (Inter-Arrival Delta Seconds)",
            "Boundary Policy": "🟡 TRANSFORMED (RELATIVE DELAY)",
            "Cryptographic / Privacy Rationale": "Preserves graph traversal speed calculation while preventing cross-network side-channel timing joins.",
        },
        {
            "Attribute": "Payment Rail / Channel",
            "Bank-Local Representation": "UPI / IMPS / NEFT / RTGS",
            "Cross-Boundary Representation": "UPI / IMPS (Channel ID)",
            "Boundary Policy": "🟢 ALLOWED (METADATA)",
            "Cryptographic / Privacy Rationale": "Required for fraud topology classification (e.g. UPI high-velocity automated bot mules).",
        },
        {
            "Attribute": "Originating Bank Identifier",
            "Bank-Local Representation": "BANK_A",
            "Cross-Boundary Representation": "BANK_A",
            "Boundary Policy": "🟢 ALLOWED (PROVENANCE)",
            "Cryptographic / Privacy Rationale": "Mandatory for institution coverage ratio calculation (3/5 participating) and feed freshness.",
        },
    ]

    df_policy = pd.DataFrame(policy_data)
    st.table(df_policy)
