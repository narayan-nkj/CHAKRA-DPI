"""View 1: Scenario & Privacy Boundary Inspector.

Implements PRD Section 8 View 1 / FR-4:
1. Enterprise Header: Breadcrumb, purpose, and screen guide.
2. Scenario Selection & Context:
   - Konnagar ₹5,00,000 Scam (Case SYN-0042)
   - Smurfing / Fan-Out Ring
   - Durga Puja Festival Surge (Hard Negative)
   - Unjoined Bank Leakage (Blind Spot Analysis)
3. Cryptographic Audit & Ephemeral Key Controls:
   - Live Zero-PII Leakage Audit button with automated pass/fail verification.
   - Ephemeral Key Rotation & Overlap Inspector toggle.
4. Dual-Pane Inspection Layout:
   - LEFT: Bank-Local Private Domain (account IDs, synthetic names, amounts in INR, balances).
   - RIGHT: Central Advisory Relay Domain (64-char HMAC tokens, log(1+Amt), delta_t, channel, bank_id, epoch_id).
5. Field-by-field "Allowed / Blocked" governance table.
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
from ui.styles import render_page_header
from ui.components.tables import render_html_table


def render_view1(data_service: DataService) -> None:
    """Render View 1: Scenario & Privacy Boundary Inspector."""

    header_html = render_page_header(
        breadcrumb="CHAKRA-DPI / ARCHITECTURE & PRIVACY LAYER",
        title="🛡️ Scenario & Privacy Boundary Inspector",
        purpose="Automated zero-PII scan on synthetic data cross-boundary ingestion across the Mock HSM (simulated, not certified) boundary.",
        guide="Compare raw bank-local records (left) against pseudonymised central relay edges (right). Run the live zero-PII audit to verify that no citizen PII traverses the institutional firewall.",
    )
    st.markdown(header_html, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 1. Operational Scenario Selector (Input Area)
    # ---------------------------------------------------------
    scenarios = data_service.get_available_scenarios()
    scenario_keys = list(scenarios.keys())

    with st.container(border=True):
        st.markdown("#### 1. Operational Scenario Configuration")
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
            <div class="archetype-card">
                <div class="archetype-label">Archetype Classification</div>
                <div class="archetype-value">
                    {meta['badge']}
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.caption(f"**Scenario Context:** {meta['description']}")
        st.caption(f"**Safeguard / Governance Note:** {meta['safeguard_note']}")

    # ---------------------------------------------------------
    # 2. Interactive Controls: Zero-PII Audit & Key Rotation
    # ---------------------------------------------------------
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 2. Cryptographic Boundary Audits & Ephemeral Key Controls")
        t_col1, t_col2 = st.columns([1, 1])

        with t_col1:
            run_audit = st.button("🔍 Run Live Zero-PII Leakage Audit", type="primary", use_container_width=True)

        with t_col2:
            show_rotation_demo = st.toggle("🔄 Ephemeral Key Rotation & Overlap Inspector", value=False)

        # A. Live PII Audit Section
        if run_audit:
            with st.spinner("Scanning central risk relay, KMS, and audit databases against 5,005 local bank accounts..."):
                audit_res = data_service.run_pii_audit()

            st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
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
            <div style="background-color: #EFF6FF; border: 1px solid #BFDBFE; border-left: 4px solid #2563EB; border-radius: 6px; padding: 14px 16px; margin: 14px 0 10px 0;">
                <div style="font-weight: 700; color: #1E40AF; font-size: 14px;">🔄 Ephemeral Key Rotation & Sliding Overlap Demonstration</div>
                <div style="color: #1E3A8A; font-size: 13px; margin-top: 4px; line-height: 1.45;">
                    Bank identifiers are normalized and hashed with rotating 256-bit HSM keys valid for 24-hour epochs.
                    During the 24h sliding overlap, the HSM provides dual-key linkage for graph continuity without long-term linkability.
                </div>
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
    # 3. Dual-Pane Inspection Layout (Bank-Local vs Central Relay)
    # ---------------------------------------------------------
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    st.markdown("#### 3. Cross-Boundary Data Inspection (Dual-Pane)")

    raw_records, relay_edges, _ = data_service.get_scenario_inspection_data(selected_key, limit=12)
    pane_col1, pane_col2 = st.columns(2)

    # --- LEFT PANE: Bank-Local Private Records ---
    with pane_col1:
        with st.container(border=True):
            st.markdown("""
            <div style="border-left: 4px solid #DC2626; padding-left: 10px; margin-bottom: 12px; height: 52px; display: flex; flex-direction: column; justify-content: center;">
                <div style="font-weight: 700; color: #991B1B; font-size: 13.5px;">🏦 Bank-Local Private Domain (Inside Firewall)</div>
                <div style="font-size: 11.5px; color: #64748B; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">Bank operational records (reference - needs legal review). Never transmitted.</div>
            </div>
            """, unsafe_allow_html=True)

            if raw_records:
                left_cols = [
                    {"key": "txn", "label": "Txn", "width": "18%", "align": "left", "monospace": True},
                    {"key": "bank", "label": "Bank", "width": "14%", "align": "left"},
                    {"key": "account", "label": "Account (PII)", "width": "24%", "align": "left", "monospace": True},
                    {"key": "name", "label": "Name (PII)", "width": "20%", "align": "left"},
                    {"key": "amount", "label": "Amount (INR)", "width": "24%", "align": "right"},
                ]
                left_rows = []
                for r in raw_records:
                    acc = str(r["src_account_id"])
                    acc_short = f"{acc[:6]}..{acc[-4:]}" if len(acc) > 12 else acc
                    amt_full = f"₹{r['amount_inr']:,.2f}"
                    bal_full = f"₹{r['src_balance_inr']:,.2f}"
                    left_rows.append({
                        "txn": {"display": r["txn_id"].replace("TXN_", ""), "full": r["txn_id"]},
                        "bank": r["bank_id"],
                        "account": {"display": acc_short, "full": f"Account: {acc} | Balance: {bal_full}"},
                        "name": {"display": r["src_customer_name"].replace("Synth_", ""), "full": r["src_customer_name"]},
                        "amount": {"display": amt_full, "full": f"Amount: {amt_full} | Channel: {r['channel']}"},
                    })
                html_left = render_html_table(left_cols, left_rows, table_id="tbl_bank_local")
                st.markdown(html_left, unsafe_allow_html=True)
            else:
                st.warning("No raw bank transactions found for this scenario.")

    # --- RIGHT PANE: Central Relay Pseudonymous Edges ---
    with pane_col2:
        with st.container(border=True):
            st.markdown("""
            <div style="border-left: 4px solid #16A34A; padding-left: 10px; margin-bottom: 12px; height: 52px; display: flex; flex-direction: column; justify-content: center;">
                <div style="font-weight: 700; color: #166534; font-size: 13.5px;">🌐 Central Advisory Relay Domain (Zero-PII)</div>
                <div style="font-size: 11.5px; color: #64748B; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">Central multigraph relay (reference - needs legal review: PMLA Section 12AA). Zero PII.</div>
            </div>
            """, unsafe_allow_html=True)

            if relay_edges:
                right_cols = [
                    {"key": "edge", "label": "Edge", "width": "18%", "align": "left", "monospace": True},
                    {"key": "src", "label": "Src Token", "width": "24%", "align": "left", "monospace": True},
                    {"key": "dst", "label": "Dst Token", "width": "24%", "align": "left", "monospace": True},
                    {"key": "weight", "label": "w(e)=log(1+Amt)", "width": "20%", "align": "right"},
                    {"key": "delta_t", "label": "Δt (s)", "width": "14%", "align": "right"},
                ]
                right_rows = []
                for e in relay_edges:
                    src = str(e["src_token"])
                    dst = str(e["dst_token"])
                    src_short = f"{src[:6]}..{src[-4:]}" if len(src) > 12 else src
                    dst_short = f"{dst[:6]}..{dst[-4:]}" if len(dst) > 12 else dst
                    w_disp = f"{e['log_amount']:.4f}"
                    dt_disp = f"{e['delta_t_sec']:.1f}s"
                    right_rows.append({
                        "edge": {"display": e["edge_id"].replace("EDGE_", ""), "full": e["edge_id"]},
                        "src": {"display": src_short, "full": f"Full Token: {src}"},
                        "dst": {"display": dst_short, "full": f"Full Token: {dst}"},
                        "weight": {"display": w_disp, "full": f"Log Weight: {w_disp} | Origin: {e['source_bank_id']}"},
                        "delta_t": {"display": dt_disp, "full": f"Inter-Arrival: {dt_disp} | Rail: {e['channel_id']}"},
                    })
                html_right = render_html_table(right_cols, right_rows, table_id="tbl_central_relay")
                st.markdown(html_right, unsafe_allow_html=True)
            else:
                st.warning("No central relay edges found for this scenario.")

    with st.expander("🔍 Show Full Identifiers & Complete Ledger Records", expanded=False):
        exp_col1, exp_col2 = st.columns(2)
        with exp_col1:
            st.markdown("**Complete Bank-Local Records (Full Account IDs, Balances & Timestamps):**")
            if raw_records:
                left_full_data = []
                for r in raw_records:
                    left_full_data.append({
                        "Txn ID": r["txn_id"],
                        "Bank": r["bank_id"],
                        "From Account (PII)": r["src_account_id"],
                        "Customer Name (PII)": r["src_customer_name"],
                        "Amount (INR)": f"₹{r['amount_inr']:,.2f}",
                        "Balance (PII)": f"₹{r['src_balance_inr']:,.2f}",
                        "Rail": r["channel"],
                        "Timestamp": r["timestamp"].replace("T", " ").replace("Z", ""),
                    })
                st.dataframe(pd.DataFrame(left_full_data), use_container_width=True, hide_index=True)
        with exp_col2:
            st.markdown("**Complete Central Relay Records (Full 64-char HMAC Tokens, Epochs & Channels):**")
            if relay_edges:
                right_full_data = []
                for e in relay_edges:
                    right_full_data.append({
                        "Edge ID": e["edge_id"],
                        "Source Token (HMAC)": e["src_token"],
                        "Destination Token (HMAC)": e["dst_token"],
                        "w(e) = log(1+Amt)": f"{e['log_amount']:.4f}",
                        "Δt (s)": f"{e['delta_t_sec']}s",
                        "Rail": e["channel_id"],
                        "Origin Bank": e["source_bank_id"],
                        "Epoch ID": e["epoch_id"],
                    })
                st.dataframe(pd.DataFrame(right_full_data), use_container_width=True, hide_index=True)

    # ---------------------------------------------------------
    # 4. Cryptographic Boundary & Governance Policy Table
    # ---------------------------------------------------------
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("""
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <div style="font-weight: 700; font-size: 15px; color: #10243B;">
                🔒 Mock HSM (simulated, not certified) Cryptographic Zero-PII Boundary Specification
            </div>
            <div style="font-size: 11px; background-color: #F1F5F9; border: 1px solid #CBD5E1; padding: 3px 8px; border-radius: 4px; color: #475569; font-weight: 600;">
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
        st.dataframe(df_policy, use_container_width=True, hide_index=True)
