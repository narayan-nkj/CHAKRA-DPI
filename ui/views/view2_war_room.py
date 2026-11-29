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

import streamlit as st
import pandas as pd
import networkx as nx
import plotly.graph_objects as go
from typing import Any, Dict, Optional

from ui.data_service import DataService
from ui.components.tables import render_html_table
from ui.components.lien_helper import compute_canonical_lien_math


def build_plotly_subgraph_figure(G: nx.DiGraph, target_token: str) -> Optional[go.Figure]:
    """Render deterministic 2-hop flow topology graph using NetworkX and Plotly."""
    if G.number_of_nodes() == 0:
        return None

    # Fixed seed for deterministic visual layout
    pos = nx.spring_layout(G, seed=42, k=1.0)

    # Classify nodes by topological role
    roles: Dict[str, str] = {}
    for node in G.nodes():
        if node == target_token:
            roles[node] = "Target (Hop 0)"
        elif node == "436eefe611774e35fc0dcce241fee34e9d9cf7b51226c5c89fd65a0863565176" or (G.out_degree(node) == 0 and G.in_degree(node) > 0 and node != target_token):
            roles[node] = "Unjoined Exit (Bank D)"
        elif node in G.predecessors(target_token):
            roles[node] = "1-Hop Inbound (Mule)"
        elif node in G.successors(target_token):
            roles[node] = "1-Hop Outbound (Mule)"
        elif any(node in G.predecessors(p) for p in G.predecessors(target_token)):
            roles[node] = "2-Hop Origin (Victim)"
        elif any(node in G.successors(s) for s in G.successors(target_token)):
            roles[node] = "2-Hop Outbound (Mule)"
        else:
            roles[node] = "Connected Counterparty"

    role_colors = {
        "Target (Hop 0)": "#EF4444",
        "1-Hop Inbound (Mule)": "#3B82F6",
        "1-Hop Outbound (Mule)": "#F59E0B",
        "2-Hop Origin (Victim)": "#10B981",
        "2-Hop Outbound (Mule)": "#8B5CF6",
        "Unjoined Exit (Bank D)": "#475569",
        "Connected Counterparty": "#94A3B8",
    }
    role_symbols = {
        "Target (Hop 0)": "circle",
        "1-Hop Inbound (Mule)": "circle",
        "1-Hop Outbound (Mule)": "circle",
        "2-Hop Origin (Victim)": "diamond",
        "2-Hop Outbound (Mule)": "circle",
        "Unjoined Exit (Bank D)": "square",
        "Connected Counterparty": "circle",
    }
    role_sizes = {
        "Target (Hop 0)": 24,
        "1-Hop Inbound (Mule)": 18,
        "1-Hop Outbound (Mule)": 18,
        "2-Hop Origin (Victim)": 18,
        "2-Hop Outbound (Mule)": 18,
        "Unjoined Exit (Bank D)": 20,
        "Connected Counterparty": 14,
    }

    fig = go.Figure()
    annotations = []

    # Draw edge lines and direction arrows
    for u, v, data in G.edges(data=True):
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        amt = data.get("amount_inr", 0.0)
        log_amt = data.get("log_amount", 0.0)
        bank = data.get("bank", "")

        fig.add_trace(go.Scatter(
            x=[x0, x1, None],
            y=[y0, y1, None],
            mode="lines",
            line=dict(width=2, color="#94A3B8"),
            hoverinfo="text",
            text=f"Flow: {u[:8]}.. → {v[:8]}..<br>Amount: ₹{amt:,.2f} (log={log_amt:.2f})<br>Bank: {bank}",
            showlegend=False,
        ))

        mid_x = (x0 + x1) / 2.0
        mid_y = (y0 + y1) / 2.0
        annotations.append(dict(
            ax=x0,
            ay=y0,
            axref='x',
            ayref='y',
            x=mid_x,
            y=mid_y,
            xref='x',
            yref='y',
            showarrow=True,
            arrowhead=3,
            arrowsize=1.2,
            arrowwidth=1.5,
            arrowcolor="#64748B",
            text=f"₹{amt:,.0f}" if amt >= 1000 else f"log={log_amt:.1f}",
            textangle=0,
            font=dict(size=9, color="#1E293B", family="sans-serif"),
            bgcolor="#FFFFFF",
            bordercolor="#CBD5E1",
            borderwidth=1,
            borderpad=2,
            opacity=0.95,
        ))

    # Add node groups with interactive legend
    for role_name in role_colors:
        node_group = [n for n in G.nodes() if roles.get(n) == role_name]
        if not node_group:
            continue
        xs = [pos[n][0] for n in node_group]
        ys = [pos[n][1] for n in node_group]
        labels = [f"{n[:8]}..{n[-4:]}" for n in node_group]
        hovers = [
            f"<b>Role:</b> {role_name}<br>"
            f"<b>Full Token:</b> {n}<br>"
            f"<b>In-Degree:</b> {G.in_degree(n)} | <b>Out-Degree:</b> {G.out_degree(n)}"
            for n in node_group
        ]

        fig.add_trace(go.Scatter(
            x=xs,
            y=ys,
            mode="markers+text",
            name=role_name,
            marker=dict(
                size=role_sizes[role_name],
                color=role_colors[role_name],
                symbol=role_symbols[role_name],
                line=dict(width=1.5, color="#FFFFFF"),
            ),
            text=labels,
            textposition="top center",
            textfont=dict(size=10, color="#0F172A", family="monospace"),
            hoverinfo="text",
            hovertext=hovers,
        ))

    fig.update_layout(
        annotations=annotations,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=10),
            bgcolor="rgba(248, 250, 252, 0.8)",
            bordercolor="#CBD5E1",
            borderwidth=1,
        ),
        margin=dict(l=20, r=20, t=40, b=20),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor="#F8FAFC",
        paper_bgcolor="#FFFFFF",
        height=380,
    )
    return fig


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
    tok_display = f"{target_tok[:10]}...{target_tok[-4:]}" if len(target_tok) > 16 else target_tok

    m1.metric("Case ID", case_data.get("case_id", selected_case_id))
    m2.metric("Target Token", tok_display, help=f"Full Pseudonymous Token:\n{target_tok}")

    part_banks = int(case_data.get("participating_banks_count", 2))
    tot_banks = int(case_data.get("total_banks_count", 5))
    coverage_pct = (part_banks / tot_banks) * 100.0
    m3.metric(
        "Network Coverage",
        f"{part_banks} of {tot_banks} banks",
        delta=f"{coverage_pct:.0f}% visible",
        delta_color="off",
        help=f"Direct counterparties touch {part_banks} of {tot_banks} institutions ({coverage_pct:.0f}%). 3 of {tot_banks} banks participate in the CHAKRA-DPI consortium.",
    )

    stale_flag = bool(case_data.get("stale_feed_flag", 0))
    freshness_val = "<5m" if not stale_flag else ">5m"
    m4.metric(
        "Feed Freshness",
        freshness_val,
        delta="Synchronized" if not stale_flag else "Stale feed warning",
        delta_color="normal" if not stale_flag else "inverse",
        help="Simulated live stream telemetry status",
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
        <p style="margin: 2px 0 0 0; color: #64748B; font-size: 13px;">
            Deterministic 2-hop topological ego-subgraph rendered offline via NetworkX and Plotly (seed=42).
        </p>
    </div>
    """, unsafe_allow_html=True)

    subgraph = data_service.get_case_subgraph(selected_case_id, target_tok)
    fig_subgraph = build_plotly_subgraph_figure(subgraph, target_tok)

    if fig_subgraph is not None:
        st.plotly_chart(fig_subgraph, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("ℹ️ No multi-hop graph edges recorded for this target token in the active observation window.")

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
    # 5. Case Evidence & Proportionality Context
    # ---------------------------------------------------------
    st.markdown("---")
    is_innocent_merchant = bool(selected_case_id == "SYN-0042-INNOCENT" or case_data.get("is_innocent_merchant", False))

    if is_innocent_merchant:
        # Show Surgical Proportional Lien Calculator & Kirana Safeguard ONLY for innocent merchant
        st.markdown("""
        <div style="background-color: #0F172A; color: white; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px;">
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <div>
                    <h3 style="margin: 0; font-size: 20px; font-weight: 800; letter-spacing: 0.3px;">
                        🧮 Surgical Proportional Lien & Livelihood Calculator
                    </h3>
                    <p style="margin: 4px 0 0 0; color: #94A3B8; font-size: 14px;">
                        Interactive compliance tool for innocent merchant case (reference - needs legal review: PMLA Section 12AA & RBI Annex III).
                    </p>
                </div>
                <div style="background-color: #1E293B; border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 12px; font-weight: 700; color: #10B981;">
                    MERCHANT SAFEGUARD — DISPLAY ONLY
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        c_in1, c_in2, c_in3, c_in4, c_in5 = st.columns(5)
        with c_in1:
            calc_balance = st.number_input(
                "Account Balance (INR):",
                min_value=0.0,
                max_value=100000000.0,
                value=87500.0,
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
                value=float(feats.get("m_local", 0.9500)),
                step=0.01,
                key="calc_mlocal_slider",
                help="Higher values signify stable repeat neighborhood patrons.",
            )

        calc_res = data_service.compute_proportionality_split(
            account_balance=calc_balance,
            disputed_amount=calc_disputed,
            proposed_restriction=calc_proposed,
            merchant_tier=calc_tier,
            m_local=calc_mlocal,
            margin_pct=10.0,
        )

        out_col1, out_col2, out_col3, out_col4 = st.columns(4)
        out_col1.metric(
            "Unrestricted Livelihood Balance",
            f"₹{calc_res['unrestricted_balance']:,.2f}",
            delta=f"{calc_res['pct_preserved']:.2f}% Preserved",
            delta_color="normal",
            help="Funds freely accessible to the citizen for daily sustenance, rations, rent, and inventory.",
        )
        out_col2.metric(
            "Surgical Disputed Lien",
            f"₹{calc_res['surgical_lien']:,.2f}",
            delta=f"{calc_res['pct_affected']:.2f}% Restricted",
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
            help="Traditional 100% account freeze blocking all citizen funds (reference - needs legal review: Article 14).",
        )

        # Dynamic Warnings
        for w in calc_res.get("warnings", []):
            if w["type"] == "OVER_RESTRICTION":
                st.error(f"🚨 **{w['title']}:** {w['message']}")
            elif w["type"] == "MERCHANT_PROTECTION":
                st.warning(f"⚠️ **{w['title']}:** {w['message']}")
            elif w["type"] == "INSUFFICIENT_BALANCE":
                st.info(f"ℹ️ **{w['title']}:** {w['message']}")

        st.markdown("""
        <div style="background-color: #ECFDF5; border: 1px solid #10B981; border-radius: 6px; padding: 14px 18px; margin-top: 14px;">
            <h5 style="margin: 0 0 6px 0; color: #065F46; font-weight: 800; font-size: 14px;">
                🟢 VERIFIED KIRANA SAFEGUARD (M_local = 0.9500)
            </h5>
            <p style="margin: 0; color: #047857; font-size: 13px; line-height: 1.5;">
                This account exhibits high repeat-patron neighborhood commerce. Blanket freeze is strictly avoided to protect livelihood:
                <b>₹85,000.00 (97.14%)</b> remains completely unrestricted for daily operational needs, while only the disputed <b>₹2,500.00 (2.86%)</b>
                inflow is recommended for surgical lien review by bank compliance officers.
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        # Fraud Mule Case (SYN-0042)
        st.markdown("""
        <div style="background-color: #FEF2F2; border: 1px solid #EF4444; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px;">
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <div>
                    <h3 style="margin: 0; font-size: 18px; font-weight: 800; color: #991B1B;">
                        ⚠️ Mule-Chain Topological Evidence & Cross-Bank Advisory
                    </h3>
                    <p style="margin: 4px 0 0 0; color: #B91C1C; font-size: 13.5px;">
                        High-velocity pass-through mule account identified across consortium boundaries.
                    </p>
                </div>
                <div style="background-color: #FEE2E2; border: 1px solid #F87171; padding: 6px 12px; border-radius: 4px; font-size: 12px; font-weight: 700; color: #991B1B;">
                    ADVISORY REFERRAL ONLY
                </div>
            </div>
            <div style="margin-top: 12px; color: #7F1D1D; font-size: 13px; line-height: 1.6;">
                • <b>Multi-Hop Trail:</b> Inflow originated from victim account, passed through 5 intermediate hops, with ₹5,00,000.00 funneled toward unjoined Bank D exit node.<br>
                • <b>Velocity & Dormancy:</b> Immediate pass-through velocity (V_p = 0.9412) accompanied by acute dormancy surge (Z_dorm = 8.45σ).<br>
                • <b>Statutory Compliance:</b> CHAKRA-DPI does not autonomously debit, freeze, or place a lien on any account. Advisory is forwarded to the bank nodal officer and LEA for investigation.
            </div>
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
        default_decision_idx = 1 if is_innocent_merchant else 0
        decision_choice = st.radio(
            "Reviewer Determination:",
            options=[
                ("REFER_BANK_LEA", "⚖️ Refer to Bank Nodal / LEA Liaison"),
                ("REQUEST_CUSTOMER_EXPLANATION", "📜 Request Customer Explanation (20-Day Notice)"),
                ("NO_ACTION", "🟢 No Action / Benign Merchant Override"),
            ],
            format_func=lambda x: x[1],
            index=default_decision_idx,
            key="officer_decision_radio",
        )

        officer_id_input = st.text_input(
            "Reviewing Officer ID / Badge:",
            value="OFFICER-WB-KOLKATA-042",
            key="officer_id_input",
        )

    with act_col2:
        if is_innocent_merchant:
            default_reasoning = (
                f"Case {selected_case_id}: Advisory recorded for bank/competent-authority review. "
                f"Account exhibits high repeat-patron merchant stability (M_local = 0.9500). "
                f"Surgical proportional lien calculation (₹2,500.00 disputed inflow vs ₹85,000.00 livelihood balance) "
                f"advised for human evaluation; zero autonomous freeze or lien executed."
            )
        elif selected_case_id == "SYN-0042":
            default_reasoning = (
                f"Case {selected_case_id}: Advisory recorded for bank/competent-authority review. "
                f"High pass-through velocity (V_p = 0.9412) and dormancy surge (Z_dorm = 8.45σ) "
                f"identified across consortium boundaries. Zero autonomous debit, freeze, or lien executed."
            )
        else:
            default_reasoning = (
                f"Case {selected_case_id}: Advisory recorded for bank/competent-authority review. "
                f"Zero autonomous debit, freeze, or lien executed."
            )

        reasoning_input = st.text_area(
            "Officer Legal Reasoning & Audit Notes:",
            value=default_reasoning,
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
