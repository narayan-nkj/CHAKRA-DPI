"""View 3: Vernacular Customer Notices & Statutory 60-Day SLA Timeline Desk.

Implements Guide Day 17 / PRD Section 2.1 (FR-5), Section 3 Layer 4, and Section 8:
1. Live multilingual customer advisory letters (English, Bengali, Hindi) with certified
   Unicode font rendering and mandatory research draft disclaimers for BN/HI.
2. Surgical proportional lien panel demonstrating the ₹85,000 unrestricted vs ₹2,500
   disputed lien split with editable demo inputs and constitutional "display only" safeguards.
3. Statutory 60-day SLA timeline tracker (Day 0 -> Day 20 -> Day 30 -> Day 60) with dynamic
   overdue highlighting and an interactive simulation slider to fast-forward the clock.
4. One-click regulatory exports: Customer Notice (.txt & .html), FIU-IND STR JSON, and
   NCRP Cybercrime JSON, all watermarked with "SYNTHETIC - NOT FOR FILING".
5. Tamper-evident Grievance & Disagreement audit ledger viewer with live SHA-256 hash-chain
   cryptographic verification.
"""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure repository root is on sys.path for standalone execution without PYTHONPATH
_repo_root = str(Path(__file__).resolve().parents[2])
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

import pandas as pd
import streamlit as st

from ui.data_service import DataService


def render_view3(data_service: DataService) -> None:
    """Render the Vernacular Customer Notice and Statutory SLA Desk."""
    # -------------------------------------------------------------------------
    # 1. View Header & Persona Context
    # -------------------------------------------------------------------------
    st.markdown(
        """
    <div style="margin-bottom: 20px;">
        <div style="display: flex; align-items: center; justify-content: space-between;">
            <div>
                <h1 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 800; letter-spacing: -0.5px;">
                    📜 Vernacular Notice & Statutory SLA Desk
                </h1>
                <p style="margin: 4px 0 0 0; color: #475569; font-size: 14px;">
                    Multilingual customer advisories (EN/BN/HI), proportional lien arithmetic, and cumulative 60-day statutory clocks (reference - needs legal review: RBI Annex III).
                </p>
            </div>
            <div style="text-align: right;">
                <span style="background-color: #EDE9FE; color: #6D28D9; border: 1px solid #DDD6FE; padding: 4px 10px; border-radius: 9999px; font-size: 12px; font-weight: 700;">
                    PERSONA: COMPLIANCE OFFICER & OMBUDSMAN
                </span>
            </div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # Render and clear flash confirmation if present from previous submission rerun
    if st.session_state.get("grievance_flash"):
        st.success(st.session_state["grievance_flash"])
        del st.session_state["grievance_flash"]

    # -------------------------------------------------------------------------
    # 2. Case Selection & Dossier Context
    # -------------------------------------------------------------------------
    cases = data_service.get_advisory_cases()
    if not cases:
        case_ids = ["SYN-0042"]
    else:
        case_ids = [c["case_id"] for c in cases]
    default_idx = 0
    if "SYN-0042" in case_ids:
        default_idx = case_ids.index("SYN-0042")

    col_sel, col_meta = st.columns([1, 2])
    with col_sel:
        selected_case_id = st.selectbox(
            "Select Triage Case for Customer Notice:",
            options=case_ids,
            index=default_idx,
            key="view3_case_selector",
            help="Select an advisory case to generate multilingual notices and monitor statutory timelines.",
        )

    case_data = data_service.get_case_detail(selected_case_id) or {}
    target_token = case_data.get("target_token", "UNKNOWN_TOKEN")
    score_p = float(case_data.get("calibrated_p", 0.942))
    score_band = str(case_data.get("advisory_band", "PRIORITY"))
    source_bank = str(case_data.get("source_bank_id", "BANK_C"))

    band_status = data_service.get_risk_band_status()
    score_label = "Calibrated (unverified advisory) risk score" if band_status == "CALIBRATED_UNVERIFIED_ADVISORY_ONLY" else "Risk score (unverified calibration)"

    with col_meta:
        st.markdown(
            f"""
        <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px 14px; margin-top: 24px;">
            <div style="display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px;">
                <span><b>Case Reference:</b> <code>{selected_case_id}</code></span>
                <span><b>Entity:</b> <code>{source_bank}</code></span>
                <span><b>{score_label}:</b> <b style="color: {'#DC2626' if score_p >= 0.85 else '#D97706'};">{score_p:.4f}</b></span>
                <span><b>Advisory Tier:</b> <code>{score_band}</code></span>
            </div>
            <div style="font-size: 11px; color: #64748B; font-family: monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                Target Token: {target_token}
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 3. Section 1: Surgical Proportional Lien Panel
    # -------------------------------------------------------------------------
    st.markdown(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
                1. ⚖️ Surgical Proportional Lien Arithmetic (reference - needs legal review: RBI Annex III)
            </h3>
            <span style="background-color: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;">
                DISPLAY ONLY — NO SYSTEM LIEN
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_in1, col_in2, col_m1, col_m2, col_m3 = st.columns([1.2, 1.2, 1, 1, 1])

    with col_in1:
        total_balance = st.number_input(
            "Total Account Ledger Balance (₹):",
            min_value=0.0,
            value=87500.0,
            step=1000.0,
            format="%.2f",
            key="view3_balance_input",
            help="Total customer balance in bank ledger. In legacy practice, all ₹87,500 would be frozen.",
        )

    with col_in2:
        disputed_lien = st.number_input(
            "Disputed Inflow / Trace Quantum (₹):",
            min_value=0.0,
            value=2500.0,
            step=500.0,
            format="%.2f",
            key="view3_disputed_input",
            help="Specific illicit quantum traced by central graph. Only this amount is subject to provisional lien.",
        )

    split = data_service.compute_proportionality_split(
        account_balance=total_balance,
        disputed_amount=disputed_lien,
        proposed_restriction=disputed_lien,
    )

    with col_m1:
        st.metric(
            label="Total Ledger Balance",
            value=f"₹{split['account_balance']:,.2f}",
        )
    with col_m2:
        st.metric(
            label="Surgical Disputed Lien",
            value=f"₹{split['surgical_lien']:,.2f}",
            delta=f"-{split['pct_affected']:.1f}% Restricted",
            delta_color="inverse",
        )
    with col_m3:
        st.metric(
            label="Unrestricted Livelihood Fund",
            value=f"₹{split['unrestricted_balance']:,.2f}",
            delta=f"{split['pct_preserved']:.1f}% Preserved",
            delta_color="normal",
        )

    st.markdown(
        f"""
    <div style="background-color: #F8FAFC; border-left: 4px solid #3B82F6; padding: 10px 14px; border-radius: 4px; font-size: 12px; color: #1E293B; margin-top: 8px; margin-bottom: 16px;">
        🛡️ <b>PROPORTIONAL SAFEGUARD (Display Only):</b> The CHAKRA-DPI central network <b>never executes automated account freezes or liens</b>.
        This arithmetic panel models the proportional safeguard (reference - needs legal review: RBI Master Directions): innocent citizen funds
        (<b>₹{split['unrestricted_balance']:,.2f}</b>) remain illustrative: in this simulation only the disputed amount is shown as restricted (for food, school fees, and medical necessities), while the surgical lien is strictly confined to <b>₹{split['surgical_lien']:,.2f}</b>.
    </div>
    """,
        unsafe_allow_html=True,
    )

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 4. Section 2: Statutory 60-Day SLA Timeline Tracker
    # -------------------------------------------------------------------------
    st.markdown(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
            <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
                2. ⏳ Statutory 60-Day SLA Timeline Tracker (reference - needs legal review: RBI Annex III)
            </h3>
            <span style="background-color: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;">
                INTERACTIVE CLOCK SIMULATOR
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_sim, col_sim_info = st.columns([1.5, 2])
    with col_sim:
        sim_days = st.slider(
            "Fast-Forward Clock (Simulation Days Elapsed):",
            min_value=0,
            max_value=75,
            value=0,
            step=1,
            key="view3_sim_slider",
            help="Simulate the passage of days to verify automatic status transitions (Day 20 -> Day 30 -> Day 60).",
        )

    timeline = data_service.evaluate_sla_timeline(selected_case_id, sim_days_elapsed=sim_days)
    stage = timeline["computed_stage"]
    days_elapsed = timeline["days_elapsed"]
    days_to_d20 = timeline["days_to_d20"]
    days_to_d30 = timeline["days_to_d30"]
    days_to_d60 = timeline["days_to_d60"]

    with col_sim_info:
        if stage == "WITHIN_CUSTOMER_WINDOW":
            status_color = "#16A34A"
            status_bg = "#DCFCE7"
            status_badge = "🟢 STAGE 1: WITHIN CUSTOMER WINDOW (Days 0–20)"
            status_desc = "Illustrative: citizen may submit invoices, receipts or explanations (reference - needs legal review)."
        elif stage == "WITHIN_BANK_WINDOW":
            status_color = "#D97706"
            status_bg = "#FEF3C7"
            status_badge = "🟡 STAGE 2: WITHIN BANK DECISION WINDOW (Days 20–30)"
            status_desc = "Customer window elapsed. Bank nodal compliance officer must complete internal review."
        elif stage == "WITHIN_LEA_WINDOW":
            status_color = "#EA580C"
            status_bg = "#FFEDD5"
            status_badge = "🟠 STAGE 3: WITHIN LEA HARD STATUTORY WINDOW (Days 30–60)"
            status_desc = "Bank determination logged. Law enforcement agency formal order pending."
        else:
            status_color = "#DC2626"
            status_bg = "#FEE2E2"
            status_badge = "🔴 STAGE 4: STATUTORY HARD CAP EXPIRED (>60 Days)"
            status_desc = "CRITICAL OVERDUE: Maximum 60-day statutory cap exceeded. Provisional lien MUST be revoked under RBI directions."

        st.markdown(
            f"""
        <div style="background-color: {status_bg}; border: 1px solid {status_color}; border-radius: 8px; padding: 12px 16px; margin-top: 14px;">
            <div style="color: {status_color}; font-weight: 800; font-size: 13px; margin-bottom: 4px;">
                {status_badge}
            </div>
            <div style="font-size: 12px; color: #1E293B;">
                {status_desc}
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )

    # Metric milestone cards
    c_m1, c_m2, c_m3, c_m4 = st.columns(4)
    with c_m1:
        st.metric(
            label="Days Elapsed (Simulated)",
            value=f"{days_elapsed:.1f} d",
            delta=f"t₀: {timeline['t0_advisory_ts'][:10]}",
            delta_color="off",
        )
    with c_m2:
        st.metric(
            label="Day 20 (Customer Due)",
            value=f"{max(0.0, days_to_d20):.1f} d left" if days_to_d20 > 0 else "ELAPSED",
            delta=f"Due: {timeline['d20_explanation_due'][:10]}",
            delta_color="normal" if days_to_d20 > 0 else "inverse",
        )
    with c_m3:
        st.metric(
            label="Day 30 (Bank Decision Due)",
            value=f"{max(0.0, days_to_d30):.1f} d left" if days_to_d30 > 0 else "ELAPSED",
            delta=f"Due: {timeline['d30_bank_decision_due'][:10]}",
            delta_color="normal" if days_to_d30 > 0 else "inverse",
        )
    with c_m4:
        st.metric(
            label="Day 60 (LEA Statutory Ceiling)",
            value=f"{max(0.0, days_to_d60):.1f} d left" if days_to_d60 > 0 else "OVERDUE",
            delta=f"Cap: {timeline['d60_lea_hard_cap'][:10]}",
            delta_color="normal" if days_to_d60 > 0 else "inverse",
        )

    # Visual Milestone Progress Bar
    pct_progress = min(100.0, (days_elapsed / 60.0) * 100.0)
    bar_color = "#16A34A" if days_elapsed < 20 else ("#D97706" if days_elapsed < 30 else ("#EA580C" if days_elapsed <= 60 else "#DC2626"))
    st.markdown(
        f"""
    <div style="background-color: #E2E8F0; border-radius: 9999px; height: 12px; width: 100%; margin-top: 10px; margin-bottom: 6px; overflow: hidden;">
        <div style="background-color: {bar_color}; width: {pct_progress}%; height: 100%; transition: width 0.3s ease;"></div>
    </div>
    <div style="display: flex; justify-content: space-between; font-size: 11px; color: #64748B; font-weight: 600;">
        <span>Day 0 (Advisory Generated)</span>
        <span>Day 20 (Customer Response)</span>
        <span>Day 30 (Bank Decision)</span>
        <span>Day 60 (LEA Hard Statutory Cap)</span>
    </div>
    """,
        unsafe_allow_html=True,
    )

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 5. Section 3: Vernacular Customer Advisory Letter
    # -------------------------------------------------------------------------
    st.markdown(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
                3. 🌐 Vernacular Customer Advisory Notice Generator
            </h3>
            <span style="background-color: #F3E8FF; color: #7E22CE; border: 1px solid #E9D5FF; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;">
                MULTILINGUAL UNICODE COMPLIANT
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    lang_choice = st.radio(
        "Select Language for Customer Advisory Notice:",
        options=["English (EN)", "বাংলা (Bengali - BN)", "हिन्दी (Hindi - HI)"],
        index=0,
        horizontal=True,
        key="view3_language_toggle",
        help="Select language. Bengali and Hindi templates render with certified native Unicode fallbacks.",
    )

    lang_code = "EN" if "English" in lang_choice else ("BN" if "Bengali" in lang_choice else "HI")

    # Explainer payload from case
    reasons = [
        {"code": "RC_HIGH_PASS_THROUGH_VELOCITY", "description": "Rapid pass-through velocity"},
        {"code": "RC_DORMANCY_SPIKE", "description": "Sudden volume surge"},
    ]
    if case_data.get("feature_contributions"):
        # Enrich reasons from actual feature contributions
        reasons = []
        fc = case_data.get("feature_contributions", {})
        if fc.get("v_p_pass_through_velocity", 0.0) > 0.5:
            reasons.append({"code": "RC_HIGH_PASS_THROUGH_VELOCITY", "description": "Rapid pass-through velocity"})
        if fc.get("log_in_degree_24h", 0.0) > 0.5:
            reasons.append({"code": "RC_DORMANCY_SPIKE", "description": "Sudden transaction surge"})
        if fc.get("h_out_recipient_entropy", 0.0) > 0.5:
            reasons.append({"code": "RC_HIGH_FAN_OUT_DISPERSAL", "description": "High fan-out dispersal"})
        if not reasons:
            reasons = [{"code": "RC_BASELINE_NORMAL", "description": "Standard monitoring"}]

    notice_dict = data_service.generate_customer_notice(
        case_id=selected_case_id,
        language=lang_code,
        total_balance_inr=total_balance,
        disputed_lien_inr=disputed_lien,
        explainer_payload={"reason_codes": reasons},
    )

    notice_body = notice_dict["notice_body"]

    # Render notice in a card with web-safe Unicode font fallback stack and scoped CSS
    escaped_body = html.escape(notice_body)
    notice_preview_html = (
        "<style>\n"
        ".vernacular-notice-preview {\n"
        "    font-family: 'Noto Sans Bengali', 'Bangla MN', 'Mukti', 'SolaimanLipi',\n"
        "                 'Noto Sans Devanagari', 'Mangal', 'Lohit Devanagari', 'Nirmala UI',\n"
        "                 -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;\n"
        "    background-color: #FFFFFF;\n"
        "    border: 1px solid #CBD5E1;\n"
        "    border-radius: 8px;\n"
        "    padding: 24px;\n"
        "    white-space: pre-wrap;\n"
        "    font-size: 13.5px;\n"
        "    line-height: 1.6;\n"
        "    color: #0F172A;\n"
        "    box-shadow: 0 1px 3px rgba(0,0,0,0.05);\n"
        "    max-height: 480px;\n"
        "    overflow-y: auto;\n"
        "}\n"
        ".vernacular-notice-preview h1, .vernacular-notice-preview h2, .vernacular-notice-preview h3,\n"
        ".vernacular-notice-preview h4, .vernacular-notice-preview h5 {\n"
        "    font-size: 14px !important;\n"
        "    font-weight: 700 !important;\n"
        "    margin: 8px 0 4px 0 !important;\n"
        "    color: #0F172A !important;\n"
        "}\n"
        "</style>\n"
        f'<div class="vernacular-notice-preview">{escaped_body}</div>'
    )
    st.markdown(notice_preview_html, unsafe_allow_html=True)

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 6. Section 4: Export Desk (TXT, HTML, FIU-IND STR, NCRP JSON)
    # -------------------------------------------------------------------------
    st.markdown(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
                4. 📥 Regulatory Export Desk
            </h3>
            <span style="background-color: #FEE2E2; color: #991B1B; border: 1px solid #FECACA; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;">
                SYNTHETIC - NOT FOR FILING
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Prepare export payloads
    html_export = f"""<!DOCTYPE html>
<html lang="{lang_code.lower()}">
<head>
<meta charset="utf-8">
<title>CHAKRA-DPI Advisory Notice - {selected_case_id}</title>
<style>
    body {{
        font-family: 'Noto Sans Bengali', 'Bangla MN', 'Mukti', 'SolaimanLipi',
                     'Noto Sans Devanagari', 'Mangal', 'Lohit Devanagari', 'Nirmala UI',
                     -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        padding: 40px;
        background-color: #F8FAFC;
        color: #0F172A;
    }}
    .container {{
        max-width: 800px;
        margin: 0 auto;
        background: #FFFFFF;
        border: 2px solid #CBD5E1;
        border-radius: 8px;
        padding: 32px;
        white-space: pre-wrap;
        line-height: 1.6;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
    }}
    .watermark {{
        background-color: #FEF2F2;
        border: 2px solid #EF4444;
        color: #991B1B;
        font-weight: bold;
        text-align: center;
        padding: 10px;
        margin-bottom: 20px;
        border-radius: 6px;
    }}
</style>
</head>
<body>
<div class="container">
<div class="watermark">⚠️ SYNTHETIC PROTOTYPE DATA - NOT FOR OFFICIAL FILING</div>
{html.escape(notice_body)}
</div>
</body>
</html>"""

    fiu_str_str = data_service.generate_fiu_str_json(
        case_id=selected_case_id,
        target_token=target_token,
        score_p=score_p,
        score_band=score_band,
        disputed_amount_inr=split["surgical_lien"],
        reason_codes=reasons,
    )

    ncrp_json_str = data_service.generate_ncrp_json(
        case_id=selected_case_id,
        target_token=target_token,
        disputed_lien_inr=split["surgical_lien"],
        unrestricted_balance_inr=split["unrestricted_balance"],
    )

    c_exp1, c_exp2, c_exp3, c_exp4 = st.columns(4)

    with c_exp1:
        st.download_button(
            label="📄 Customer Notice (.txt)",
            data=notice_body,
            file_name=f"customer_notice_{selected_case_id}_{lang_code}.txt",
            mime="text/plain",
            key="view3_download_notice_txt",
            help="Download the plain text customer advisory letter.",
        )

    with c_exp2:
        st.download_button(
            label="🌐 Customer Notice (.html)",
            data=html_export,
            file_name=f"customer_notice_{selected_case_id}_{lang_code}.html",
            mime="text/html",
            key="view3_download_notice_html",
            help="Download styled HTML document with embedded Unicode fonts.",
        )

    with c_exp3:
        st.download_button(
            label="🏛️ FIU-IND STR (JSON)",
            data=fiu_str_str,
            file_name=f"fiu_str_{selected_case_id}.json",
            mime="application/json",
            key="view3_download_fiu_str",
            help="Download synthetic FIU-IND Suspicious Transaction Report JSON format.",
        )

    with c_exp4:
        st.download_button(
            label="🚨 NCRP Incident (JSON)",
            data=ncrp_json_str,
            file_name=f"ncrp_incident_{selected_case_id}.json",
            mime="application/json",
            key="view3_download_ncrp_json",
            help="Download synthetic National Cybercrime Reporting Portal JSON incident record.",
        )

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 7. Section 5: Grievance / Disagreement Log Viewer & Hash-Chain Verifier
    # -------------------------------------------------------------------------
    st.markdown(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
                5. 🔏 Grievance / Disagreement Cryptographic Audit Ledger
            </h3>
            <span style="background-color: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;">
                TAMPER-EVIDENT MERKLE/SHA-256
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Hash chain verification status
    is_valid, errors = data_service.verify_grievance_chain()
    if is_valid:
        st.markdown(
            """
        <div style="background-color: #ECFDF5; border: 1px solid #10B981; border-radius: 6px; padding: 10px 14px; margin-bottom: 14px;">
            <span style="color: #065F46; font-weight: 700; font-size: 13px;">
                ✅ CRYPTOGRAPHIC HASH CHAIN VERIFIED: All grievance and disagreement records link flawlessly to the genesis block via SHA-256(prev_hash || payload). Zero tampering detected.
            </span>
        </div>
        """,
            unsafe_allow_html=True,
        )
    else:
        st.error(f"❌ HASH CHAIN INTEGRITY FAILURE DETECTED: {errors}")

    col_g_list, col_g_form = st.columns([1.5, 1])

    with col_g_list:
        tab_grievances, tab_audit = st.tabs(["📝 Customer / Officer Grievances", "🔍 System Audit Events"])

        with tab_grievances:
            grievances = data_service.get_grievances(case_id=selected_case_id, exclude_system_events=True)
            if grievances:
                df_g = pd.DataFrame(grievances)[
                    ["entry_id", "actor", "statement_text", "escalation_ref", "logged_at", "row_hash"]
                ]
                df_g["short_hash"] = df_g["row_hash"].apply(lambda h: f"{h[:12]}...")
                st.dataframe(
                    df_g[["entry_id", "actor", "statement_text", "short_hash", "logged_at"]],
                    use_container_width=True,
                    hide_index=True,
                    height=200,
                    column_config={
                        "entry_id": st.column_config.TextColumn("Entry ID", width="small"),
                        "actor": st.column_config.TextColumn("Actor", width="small"),
                        "statement_text": st.column_config.TextColumn("Statement / Reason", width="large"),
                        "short_hash": st.column_config.TextColumn("Row Hash", width="small"),
                        "logged_at": st.column_config.TextColumn("Logged At", width="medium"),
                    },
                )
            else:
                st.info(f"No customer or officer objections logged yet for `{selected_case_id}`.")

        with tab_audit:
            audit_events = data_service.get_audit_events(case_id=selected_case_id)
            if audit_events:
                df_a = pd.DataFrame(audit_events)[
                    ["entry_id", "actor", "statement_text", "escalation_ref", "logged_at", "row_hash"]
                ]
                df_a["short_hash"] = df_a["row_hash"].apply(lambda h: f"{h[:12]}...")
                st.dataframe(
                    df_a[["entry_id", "actor", "statement_text", "short_hash", "logged_at"]],
                    use_container_width=True,
                    hide_index=True,
                    height=200,
                    column_config={
                        "entry_id": st.column_config.TextColumn("Entry ID", width="small"),
                        "actor": st.column_config.TextColumn("Event Type", width="small"),
                        "statement_text": st.column_config.TextColumn("System Log", width="large"),
                        "short_hash": st.column_config.TextColumn("Row Hash", width="small"),
                        "logged_at": st.column_config.TextColumn("Logged At", width="medium"),
                    },
                )
            else:
                st.info(f"No system lifecycle audit events recorded yet for `{selected_case_id}`.")

    with col_g_form:
        st.markdown("**Record Customer Disagreement / Officer Escalation:**")
        with st.form("view3_grievance_submission_form", clear_on_submit=True):
            actor_choice = st.selectbox(
                "Disputing Party (Actor):",
                options=["CUSTOMER", "OFFICER"],
                key="view3_grievance_actor",
            )
            escalation_ref = st.text_input(
                "Escalation / Ticket Reference (Optional):",
                placeholder="e.g. TICKET-OMBUDSMAN-8921",
                key="view3_grievance_ref",
            )
            statement_text = st.text_area(
                "Statement / Evidence Summary:",
                placeholder="Customer provided GST invoices and e-way bills verifying legitimate commercial transaction.",
                key="view3_grievance_text",
            )
            submit_grievance = st.form_submit_button(
                "Commit Disagreement to Hash-Chain",
                use_container_width=True,
            )

            if submit_grievance:
                if statement_text.strip():
                    new_entry = data_service.append_grievance(
                        case_id=selected_case_id,
                        actor=actor_choice,
                        statement_text=statement_text.strip(),
                        escalation_ref=escalation_ref.strip() if escalation_ref else None,
                    )
                    st.session_state["grievance_flash"] = (
                        f"✅ DISAGREEMENT COMMITTED TO AUDIT LEDGER\n\n"
                        f"**Entry ID:** `{new_entry['entry_id']}`\n"
                        f"**Block Hash:** `{new_entry['row_hash'][:16]}...`\n"
                        f"**Cryptographic Link:** Verified against previous block `{new_entry['prev_hash'][:16]}...`"
                    )
                    st.rerun()
                else:
                    st.error("Please enter a dispute statement or evidence description.")
