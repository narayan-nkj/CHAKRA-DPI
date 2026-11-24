r"""View 2: Nodal Officer War-Room Desk & Proportionality Console.

Implements PRD Section 8 View 2 / FR-4 & Guide Day 22 (Phase 16):
1. Case Triage & Dossier Selection (Flagship CASE SYN-0042).
2. Risk Band Status Label (CALIBRATED_UNVERIFIED_ADVISORY_ONLY vs UNCALIBRATED) next to every score.
3. Signed Feature Contributions ($C_i = w_i \cdot x_i$) & SHAP-style Explainability.
4. Linked-Token Multi-Hop Subgraph Neighborhood.
5. Proportionality Calculator Panel:
   - Inputs: balance, disputed amount, proposed hold, merchant tier, M_local.
   - Outputs: unrestricted vs. disputed-lien split, balance affected %, blanket freeze contrast.
   - Proportionality & Merchant Protection warnings.
   - Constitutional text note: officer decides; blanket freeze is NOT what the system recommends.
6. Human Officer Review Actions & Hash-Chained Audit Ledger logging.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure repository root is on sys.path for standalone execution without PYTHONPATH
_repo_root = str(Path(__file__).resolve().parents[2])
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

import json
import streamlit as st
import pandas as pd
from typing import Any, Dict, Optional

from ui.data_service import DataService
from ui.components.tables import render_html_table


def render_view2(data_service: DataService) -> None:
    """Render View 2: Nodal Officer War-Room Desk & Proportionality Calculator."""

    st.markdown(r"""
    <div style="margin-bottom: 24px;">
        <h2 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 700;">
            ⚖️ Nodal Officer War-Room Desk
        </h2>
        <p style="margin: 4px 0 0 0; color: #475569; font-size: 15px;">
            Case triage console, signed feature contributions (SHAP-style weight × feature value), graph evidence, and surgical livelihood calculator.
        </p>
    </div>
    """, unsafe_allow_html=True)

    risk_status_label = data_service.get_risk_band_status()

    # ---------------------------------------------------------
    # 1. Case Selection & Dossier Header
    # ---------------------------------------------------------
    cases = data_service.get_advisory_cases()
    if not cases:
        # Fallback synthetic case if database is empty
        cases = [{
            "case_id": "SYN-0042",
            "score_band": "PRIORITY",
            "score_p": 0.9892,
            "target_token": "fd3e89a0c32e407b3851990535a9afd73732be0b1c959cbf072275edf161d6dc",
            "participating_banks_count": 2,
            "total_banks_count": 5,
        }]

    case_ids = [c["case_id"] for c in cases]
    default_idx = case_ids.index("SYN-0042") if "SYN-0042" in case_ids else 0

    sel_col1, sel_col2 = st.columns([3, 2])
    with sel_col1:
        selected_case_id = st.selectbox(
            "Select Advisory Case Dossier for Review:",
            options=case_ids,
            index=default_idx,
            key="war_room_case_selector",
        )

    case_data = data_service.get_case_detail(selected_case_id) or cases[0]

    with sel_col2:
        score_val = float(case_data.get("score_p", 0.50))
        band_val = str(case_data.get("score_band", "REVIEW"))
        badge_bg = "#FEE2E2" if band_val == "PRIORITY" else ("#FEF3C7" if band_val in ["REVIEW", "ADDITIONAL_REVIEW"] else "#DCFCE7")
        badge_fg = "#991B1B" if band_val == "PRIORITY" else ("#92400E" if band_val in ["REVIEW", "ADDITIONAL_REVIEW"] else "#166534")

        st.markdown(f"""
        <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px 14px; margin-top: 24px;">
            <div style="font-size: 11px; text-transform: uppercase; font-weight: 700; color: #64748B;">Model Risk Determination</div>
            <div style="display: flex; align-items: center; gap: 8px; margin-top: 4px;">
                <span style="background-color: {badge_bg}; color: {badge_fg}; font-weight: 800; font-size: 13px; padding: 3px 8px; border-radius: 4px;">
                    {band_val} ({score_val:.4f})
                </span>
                <span style="background-color: #EFF6FF; color: #1E40AF; border: 1px solid #BFDBFE; font-weight: 700; font-size: 11px; padding: 2px 6px; border-radius: 4px;">
                    🏷️ {risk_status_label}
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 2. Case Telemetry Cards
    # ---------------------------------------------------------
    m1, m2, m3, m4 = st.columns(4)
    target_tok = str(case_data.get("target_token", ""))
    tok_display = f"{target_tok[:12]}...{target_tok[-6:]}" if len(target_tok) > 20 else target_tok

    m1.metric("Case Identifier", case_data.get("case_id", selected_case_id))
    m2.metric("Target Pseudonymous Token", tok_display, help=target_tok)

    part_banks = int(case_data.get("participating_banks_count", 2))
    tot_banks = int(case_data.get("total_banks_count", 5))
    coverage_pct = (part_banks / tot_banks) * 100.0
    m3.metric(
        "Consortium Coverage in Case",
        f"{part_banks} of {tot_banks} banks ({coverage_pct:.0f}%)",
        delta=f"Consortium: 3 of {tot_banks} participating",
        delta_color="off",
        help=f"Direct counterparties in this case touch {part_banks} of {tot_banks} institutions ({coverage_pct:.0f}%). 3 of {tot_banks} banks participate in the CHAKRA-DPI consortium.",
    )

    stale_flag = bool(case_data.get("stale_feed_flag", 0))
    freshness_val = "<5m" if not stale_flag else ">5m"
    m4.metric(
        "Telemetry Freshness",
        "Simulated feed",
        delta=f"Freshness: {freshness_val} (Synchronized)" if not stale_flag else "Stale feed warning",
        delta_color="normal" if not stale_flag else "inverse",
    )

    if part_banks < tot_banks:
        st.warning(
            f"⚠️ **PARTIAL NETWORK VISIBILITY WARNING ({part_banks} of {tot_banks} Banks Visible):** "
            f"Direct counterparties in this case touch {part_banks} of {tot_banks} total institutions (while 3 of {tot_banks} banks participate in the CHAKRA-DPI network). "
            f"Observability ceases when funds flow into non-participating regional institutions (Bank D, Bank E), where central cross-bank telemetry cannot be tracked. Human review required."
        )

    # ---------------------------------------------------------
    # 3. Signed Feature Decomposition & Explainability
    # ---------------------------------------------------------
    st.markdown("---")
    st.markdown(r"""
    <div style="margin-bottom: 14px;">
        <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
            📊 Signed Feature Contributions & Reasoning
        </h3>
        <p style="margin: 2px 0 0 0; color: #64748B; font-size: 13px;">
            Linear additive explainability: Positive weights drive risk upward; negative weights (local merchant stability) actively protect accounts.
        </p>
    </div>
    """, unsafe_allow_html=True)
    st.latex(r"C_i = w_i \cdot x_i")

    feats = case_data.get("feature_values", {})
    contribs = case_data.get("feature_contributions", {})

    feat_cols = st.columns(4)
    with feat_cols[0]:
        vp_val = float(feats.get("v_p", 0.7635))
        vp_cont = float(contribs.get("v_p", 0.0))
        st.metric("Pass-Through Velocity (V_p)", f"{vp_val:.4f}", delta=f"{vp_cont:+.4f} risk" if vp_cont != 0 else "High Inflow Velocity")
        st.caption("`RC_HIGH_PASS_THROUGH_VELOCITY`")
        st.caption("Displayed for review; zero weight in this baseline model (see model card)")

    with feat_cols[1]:
        zd_val = float(feats.get("z_dormancy", 1567.46))
        zd_cont = float(contribs.get("z_dormancy", 7.0744))
        st.metric("Dormancy Surge (Z_dormancy)", f"{zd_val:.1f}σ", delta=f"{zd_cont:+.4f} risk")
        st.caption("`RC_DORMANCY_SPIKE`")
        st.caption("Unbounded z-score; value is large because the account history is very short (see model card limitations)")

    with feat_cols[2]:
        ml_val = float(feats.get("m_local", 0.6244))
        ml_cont = float(contribs.get("m_local", -0.0266))
        # Positive contribution increases risk (up arrow, normal/risk color);
        # negative contribution decreases risk / provides merchant protection (down arrow, inverse/protective color).
        if ml_cont < 0:
            ml_delta_label = f"{ml_cont:+.4f} (Protective)"
            ml_delta_color = "inverse"
        elif ml_cont > 0:
            ml_delta_label = f"{ml_cont:+.4f} (Raises risk)"
            ml_delta_color = "normal"
        else:
            ml_delta_label = "0.0000 (Neutral)"
            ml_delta_color = "off"
        st.metric("Merchant Stability (M_local)", f"{ml_val:.4f}", delta=ml_delta_label, delta_color=ml_delta_color)
        st.caption("`RC_LOCAL_MERCHANT_PROTECTION`")

    with feat_cols[3]:
        hout_val = float(feats.get("h_out", 0.0))
        st.metric("Dispersal Entropy (H_out)", f"{hout_val:.4f}", delta="Single Exit Hop")
        st.caption("`RC_BASELINE_NORMAL_ACTIVITY`")

    st.markdown("""
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 10px 14px; margin-top: 10px; font-size: 12px; color: #475569;">
        🛡️ <b>PRD Section 2.2 / NFR:</b> Protected attributes are excluded by design and checked by an automated test (see tests).
    </div>
    """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 4. Multi-Hop Graph Neighborhood (Ego-Subgraph)
    # ---------------------------------------------------------
    st.markdown("---")
    st.markdown("""
    <div style="margin-bottom: 12px;">
        <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
            🌐 2-Hop Graph Neighborhood & Flow Topology
        </h3>
    </div>
    """, unsafe_allow_html=True)

    linked_tokens = case_data.get("linked_tokens", [])
    if linked_tokens:
        subgraph_cols = [
            {"key": "token", "label": "Token (HMAC)", "width": "26%", "align": "left", "monospace": True},
            {"key": "role", "label": "Role / Distance", "width": "22%", "align": "left"},
            {"key": "in_deg", "label": "In-Deg", "width": "12%", "align": "right"},
            {"key": "out_deg", "label": "Out-Deg", "width": "12%", "align": "right"},
            {"key": "in_vol", "label": "Inflow (INR)", "width": "14%", "align": "right"},
            {"key": "out_vol", "label": "Outflow (INR)", "width": "14%", "align": "right"},
        ]
        subgraph_rows = []
        for lt in linked_tokens:
            tok = str(lt.get("token", ""))
            tok_short = f"{tok[:8]}..{tok[-6:]}" if len(tok) > 16 else tok
            in_v = float(lt.get("in_volume_inr", 0))
            out_v = float(lt.get("out_volume_inr", 0))
            subgraph_rows.append({
                "token": {"display": tok_short, "full": f"Full Token: {tok}"},
                "role": "Target (Hop 0)" if lt.get("is_target") else f"Neighbor (Hop {lt.get('hop_distance', 1)})",
                "in_deg": str(lt.get("in_degree", 0)),
                "out_deg": str(lt.get("out_degree", 0)),
                "in_vol": {"display": f"₹{in_v:,.0f}", "full": f"Exact Inflow: ₹{in_v:,.2f}"},
                "out_vol": {"display": f"₹{out_v:,.0f}", "full": f"Exact Outflow: ₹{out_v:,.2f}"},
            })
        html_subgraph = render_html_table(subgraph_cols, subgraph_rows, table_id="tbl_subgraph_topology")
        st.markdown(html_subgraph, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 5. PROPORTIONALITY CALCULATOR PANEL (Mandatory Feature)
    # ---------------------------------------------------------
    st.markdown("---")
    st.markdown("""
    <div style="background-color: #0F172A; color: white; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px;">
        <div style="display: flex; align-items: center; justify-content: space-between;">
            <div>
                <h3 style="margin: 0; font-size: 20px; font-weight: 800; letter-spacing: 0.3px;">
                    🧮 Surgical Proportional Lien & Livelihood Calculator
                </h3>
                <p style="margin: 4px 0 0 0; color: #94A3B8; font-size: 14px;">
                    Interactive compliance tool to evaluate proportional remedy (reference - needs legal review: PMLA Section 12AA & RBI Annex III).
                </p>
            </div>
            <div style="background-color: #1E293B; border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 12px; font-weight: 700; color: #F59E0B;">
                DISPLAY ONLY — NO SYSTEM FREEZE
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Calculator Inputs
    c_in1, c_in2, c_in3, c_in4, c_in5 = st.columns(5)

    with c_in1:
        calc_balance = st.number_input(
            "Account Balance (INR):",
            min_value=0.0,
            max_value=100000000.0,
            value=85000.0,
            step=1000.0,
            key="calc_balance_input",
            help="Total available balance inside bank-local core ledger.",
        )

    with c_in2:
        calc_disputed = st.number_input(
            "Disputed Suspect Flow (INR):",
            min_value=0.0,
            max_value=100000000.0,
            value=2500.0,
            step=500.0,
            key="calc_disputed_input",
            help="Traced quantum of illicit money entering this account.",
        )

    with c_in3:
        calc_proposed = st.number_input(
            "Proposed Restrictive Hold (INR):",
            min_value=0.0,
            max_value=100000000.0,
            value=2500.0,
            step=500.0,
            key="calc_proposed_input",
            help="Hold quantum proposed for compliance review.",
        )

    with c_in4:
        calc_tier = st.selectbox(
            "Merchant Business Tier:",
            options=[
                "Kirana / Micro-Merchant (Tier 1)",
                "Small Retail (Tier 2)",
                "None / Retail Personal Account",
                "Medium / Commercial (Tier 3)",
            ],
            index=0,
            key="calc_tier_select",
        )

    with c_in5:
        calc_mlocal = st.slider(
            "Local Stability Index (M_local):",
            min_value=0.0,
            max_value=1.0,
            value=float(feats.get("m_local", 0.6244)),
            step=0.01,
            key="calc_mlocal_slider",
            help="Higher values signify stable repeat neighborhood patrons.",
        )

    # Perform calculation
    calc_res = data_service.compute_proportionality_split(
        account_balance=calc_balance,
        disputed_amount=calc_disputed,
        proposed_restriction=calc_proposed,
        merchant_tier=calc_tier,
        m_local=calc_mlocal,
        margin_pct=10.0,
    )

    # Calculator Output Metric Cards
    out_col1, out_col2, out_col3, out_col4 = st.columns(4)

    out_col1.metric(
        "Unrestricted Livelihood Balance",
        f"₹{calc_res['unrestricted_balance']:,.2f}",
        delta=f"{calc_res['pct_preserved']:.1f}% Preserved",
        delta_color="normal",
        help="Funds freely accessible to the citizen for daily sustenance, rations, rent, and medical care.",
    )

    out_col2.metric(
        "Surgical Disputed Lien",
        f"₹{calc_res['surgical_lien']:,.2f}",
        delta=f"{calc_res['pct_affected']:.1f}% Restricted",
        delta_color="inverse",
        help="Isolated lien placed solely on the traced suspect amount pending 60-day inquiry.",
    )

    out_col3.metric(
        "Balance Affected Ratio",
        f"{calc_res['pct_affected']:.2f}%",
        help="Percentage of the citizen's balance placed under dispute hold.",
    )

    out_col4.metric(
        "Legacy Blanket Freeze Contrast",
        f"₹{calc_res['blanket_freeze_amount']:,.2f}",
        delta="100% Frozen (Prohibited)",
        delta_color="inverse",
        help="Traditional 100% account freeze blocking all citizen funds, evaluated for proportionality (reference - needs legal review: Article 14).",
    )

    # Dynamic Warnings
    for w in calc_res["warnings"]:
        if w["type"] == "OVER_RESTRICTION":
            st.error(f"🚨 **{w['title']}:** {w['message']}")
        elif w["type"] == "MERCHANT_PROTECTION":
            st.warning(f"⚠️ **{w['title']}:** {w['message']}")
        elif w["type"] == "INSUFFICIENT_BALANCE":
            st.info(f"ℹ️ **{w['title']}:** {w['message']}")

    # Constitutional Text Note
    st.markdown("""
    <div style="background-color: #FEF3C7; border: 1px solid #F59E0B; border-radius: 6px; padding: 14px 18px; margin-top: 14px;">
        <h5 style="margin: 0 0 6px 0; color: #92400E; font-weight: 800; font-size: 14px;">
            🏛️ CONSTITUTIONAL SAFEGUARD & STATUTORY COMPLIANCE DIRECTIVE (DISPLAY ONLY)
        </h5>
        <p style="margin: 0; color: #78350F; font-size: 13px; line-height: 1.5;">
            <b>The human compliance officer, not the algorithm, determines all legal and banking actions.</b>
            A blanket freeze (100% balance restriction) is <b>NOT what CHAKRA-DPI recommends</b>.
            Under proportional remedy principles (reference - needs legal review: Article 14, RBI guidelines), freezing an entire account for a fractionally
            disputed sum violates natural justice and paralyzes innocent livelihoods.
            Surgical proportional liens secure the disputed transaction while leaving everyday funds accessible.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 6. Human Officer Review Actions & Audit Trail
    # ---------------------------------------------------------
    st.markdown("---")
    st.markdown("""
    <div style="margin-bottom: 12px;">
        <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
            ✍️ Human Officer Review & Non-Repudiation Logging
        </h3>
        <p style="margin: 2px 0 0 0; color: #64748B; font-size: 13px;">
            Every review decision is cryptographically appended to the SHA-256 hash-chained audit ledger.
        </p>
    </div>
    """, unsafe_allow_html=True)

    act_col1, act_col2 = st.columns([2, 3])

    with act_col1:
        decision_choice = st.radio(
            "Reviewer Determination:",
            options=[
                ("REFER_BANK_LEA", "⚖️ Refer to Bank Nodal / LEA Liaison"),
                ("REQUEST_CUSTOMER_EXPLANATION", "📜 Request Customer Explanation (20-Day Notice)"),
                ("NO_ACTION", "🟢 No Action / Benign Merchant Override"),
            ],
            format_func=lambda x: x[1],
            index=1,
            key="officer_decision_radio",
        )

        officer_id_input = st.text_input(
            "Reviewing Officer ID / Badge:",
            value="OFFICER-WB-KOLKATA-042",
            key="officer_id_input",
        )

    with act_col2:
        reasoning_input = st.text_area(
            "Officer Legal Reasoning & Audit Notes:",
            value=(
                f"Case {selected_case_id}: Account evaluated as Kirana merchant under scam flow. "
                f"Applied surgical proportional lien of INR {calc_res['surgical_lien']:,.2f} "
                f"while protecting INR {calc_res['unrestricted_balance']:,.2f} operational working capital. "
                f"Statutory 20-day notice queued (reference - needs legal review: RBI Annex III)."
            ),
            height=120,
            key="officer_reasoning_input",
        )

        submit_decision = st.button("💾 Commit Officer Review Decision to Hash-Chained Audit Ledger", type="primary")

    if submit_decision:
        try:
            logged_rec = data_service.log_reviewer_decision(
                case_id=selected_case_id,
                reviewer_id=officer_id_input,
                decision_type=decision_choice[0],
                officer_reasoning=reasoning_input,
            )
            st.success(
                f"✅ **DECISION COMMITTED TO AUDIT LEDGER** — Decision ID: `{logged_rec['decision_id']}` | "
                f"Row Hash: `{logged_rec['row_hash'][:16]}...` | Prev Hash: `{logged_rec['prev_hash'][:16]}...`"
            )
        except Exception as ex:
            st.error(f"Failed to commit decision: {ex}")

    # Display audit trail history
    recent_decisions = data_service.get_reviewer_decisions()
    if recent_decisions:
        st.markdown("##### 📜 Recent Hash-Chained Reviewer Audit Trail")
        dec_rows = []
        for d in recent_decisions[:5]:
            dec_rows.append({
                "Decision ID": d.get("decision_id"),
                "Case ID": d.get("case_id"),
                "Reviewer": d.get("reviewer_id"),
                "Decision": d.get("decision_type"),
                "Reasoning": d.get("officer_reasoning")[:60] + "..." if len(d.get("officer_reasoning", "")) > 60 else d.get("officer_reasoning"),
                "Row Hash (SHA-256)": f"{d.get('row_hash', '')[:12]}...",
                "Timestamp": d.get("decided_at", "").replace("T", " ")[:19],
            })
        st.dataframe(
            pd.DataFrame(dec_rows),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Decision ID": st.column_config.TextColumn("Decision ID", width="small"),
                "Case ID": st.column_config.TextColumn("Case ID", width="small"),
                "Reviewer": st.column_config.TextColumn("Reviewer", width="small"),
                "Decision": st.column_config.TextColumn("Decision", width="small"),
                "Reasoning": st.column_config.TextColumn("Reasoning", width="large"),
                "Row Hash (SHA-256)": st.column_config.TextColumn("Row Hash (SHA-256)", width="small"),
                "Timestamp": st.column_config.TextColumn("Timestamp", width="small"),
            },
        )

    # ---------------------------------------------------------
    # 7. Downloadable Structured Anomaly Dossier (JSON & CSV Export)
    # ---------------------------------------------------------
    st.markdown("---")
    st.markdown("""
    <div style="margin-bottom: 12px;">
        <h3 style="margin: 0; color: #0F172A; font-size: 18px; font-weight: 700;">
            📥 Downloadable Structured Anomaly Report
        </h3>
        <p style="margin: 2px 0 0 0; color: #64748B; font-size: 13px;">
            Export standardized detection dossier for compliance records, law enforcement coordination, or internal analytics (JSON / CSV).
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Determine latest review status for selected case
    latest_review_status = "PENDING_NODAL_REVIEW"
    if recent_decisions:
        for d in recent_decisions:
            if d.get("case_id") == selected_case_id:
                latest_review_status = str(d.get("decision_type", "REVIEWED"))
                break

    # Build structured anomaly record
    report_dict = {
        "detection_id": str(case_data.get("case_id", selected_case_id)),
        "detected_object": str(case_data.get("target_token", "")),
        "confidence_score": float(round(score_val, 4)),
        "risk_score": float(round(score_val, 4)),
        "risk_band": str(band_val),
        "transaction_references": [
            str(lt.get("token", ""))[:16] + "..." for lt in linked_tokens[:5]
        ] if linked_tokens else [f"TXN-REF-{selected_case_id}"],
        "graph_related_evidence": {
            "pass_through_velocity_vp": float(feats.get("v_p", 0.0)),
            "dispersal_entropy_hout": float(feats.get("h_out", 0.0)),
            "dormancy_surge_zd": float(feats.get("z_dormancy", 0.0)),
            "merchant_stability_mlocal": float(feats.get("m_local", 0.0)),
            "participating_banks_coverage": f"{part_banks} of {tot_banks}",
        },
        "detection_timestamp": str(case_data.get("created_at", "2026-11-24T00:00:00Z")),
        "review_status": latest_review_status,
        "explanation": (
            f"Case {selected_case_id} scored in {band_val} band (p={score_val:.4f}). "
            f"Dormancy spike Z={feats.get('z_dormancy', 0):.1f}σ, "
            f"Pass-through velocity V_p={feats.get('v_p', 0):.4f}, "
            f"Merchant stability M_local={feats.get('m_local', 0):.4f}."
        ),
        "disclaimer": (
            "Advisory risk determination only. Generated from synthetic prototype data. "
            "Human nodal officer review required under RBI Annex III safeguards."
        ),
    }

    report_json_str = json.dumps(report_dict, indent=2, ensure_ascii=False)

    # Flatten for CSV export
    report_csv_df = pd.DataFrame([{
        "detection_id": report_dict["detection_id"],
        "detected_object": report_dict["detected_object"],
        "confidence_score": report_dict["confidence_score"],
        "risk_score": report_dict["risk_score"],
        "risk_band": report_dict["risk_band"],
        "transaction_references": "; ".join(report_dict["transaction_references"]),
        "velocity_vp": report_dict["graph_related_evidence"]["pass_through_velocity_vp"],
        "entropy_hout": report_dict["graph_related_evidence"]["dispersal_entropy_hout"],
        "dormancy_zd": report_dict["graph_related_evidence"]["dormancy_surge_zd"],
        "merchant_mlocal": report_dict["graph_related_evidence"]["merchant_stability_mlocal"],
        "detection_timestamp": report_dict["detection_timestamp"],
        "review_status": report_dict["review_status"],
        "explanation": report_dict["explanation"],
    }])
    report_csv_str = report_csv_df.to_csv(index=False)

    c_dl1, c_dl2 = st.columns(2)
    with c_dl1:
        st.download_button(
            label="📥 Download Anomaly Dossier (JSON)",
            data=report_json_str,
            file_name=f"anomaly_dossier_{selected_case_id}.json",
            mime="application/json",
            key="view2_download_json_dossier",
            help="Download structured JSON report containing detection ID, graph evidence, risk scores, and review status.",
        )
    with c_dl2:
        st.download_button(
            label="📊 Download Anomaly Report (CSV)",
            data=report_csv_str,
            file_name=f"anomaly_report_{selected_case_id}.csv",
            mime="text/csv",
            key="view2_download_csv_report",
            help="Download flat tabular CSV report suitable for spreadsheet analysis and audit archives.",
        )
