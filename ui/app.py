"""CHAKRA-DPI Nodal Officer War-Room Dashboard (Streamlit).

Main entrypoint and navigation shell:
1. Persistent top banner on EVERY page: "ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions."
2. Sidebar system telemetry: run_id, model_version, feature_version, feed freshness, and operating mode switch.
3. Multi-page router:
   - View 1: Scenario & Privacy Boundary Inspector (Active)
   - View 2: Nodal Officer War-Room Desk (Preview)
   - View 3: Vernacular Notice & RBI SLA Desk (Preview)
   - View 4: Evaluation & Governance Laboratory (Preview)
"""

from __future__ import annotations

import streamlit as st

from ui.data_service import DataService
from ui.views.view1_privacy import render_view1

# Initialize session state variables
if "view1_scenario_selector" not in st.session_state:
    st.session_state["view1_scenario_selector"] = "konnagar"

# -----------------------------------------------------------------------------
# 1. Page Configuration & Professional Theme
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="CHAKRA-DPI | Nodal Officer War-Room",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom styling for high projector visibility and crisp enterprise UI
st.markdown("""
<style>
    /* Global styling */
    .stApp {
        background-color: #FFFFFF;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }
    
    /* Persistent top banner styling */
    .persistent-advisory-banner {
        background-color: #FEF3C7;
        border: 2px solid #F59E0B;
        border-radius: 8px;
        padding: 12px 18px;
        margin-bottom: 24px;
        text-align: center;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }
    .persistent-advisory-banner-text {
        color: #92400E;
        font-weight: 800;
        font-size: 15px;
        letter-spacing: 0.6px;
        text-transform: uppercase;
    }

    /* Metric cards styling */
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricLabel"] {
        color: #64748B;
        font-weight: 600;
        font-size: 13px;
    }
    div[data-testid="stMetricValue"] {
        color: #0F172A;
        font-weight: 800;
    }

    /* Sidebar headers */
    .sidebar-header {
        font-size: 20px;
        font-weight: 800;
        color: #0F172A;
        letter-spacing: -0.5px;
        margin-bottom: 2px;
    }
    .sidebar-sub {
        font-size: 12px;
        color: #64748B;
        font-weight: 600;
        text-transform: uppercase;
        margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# 2. Persistent Top Advisory Banner (Mandatory on EVERY page)
# -----------------------------------------------------------------------------
st.markdown("""
<div class="persistent-advisory-banner">
    <span class="persistent-advisory-banner-text">
        ⚠️ ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions.
    </span>
</div>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# 3. Sidebar Router & Telemetry Controls
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="sidebar-header">🛡️ CHAKRA-DPI</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-sub">Nodal Officer War-Room & Governance Desk</div>', unsafe_allow_html=True)

    # Operating Mode Toggle: Standalone vs FastAPI
    mode_selection = st.radio(
        "Operating Architecture:",
        options=["Standalone (Direct SQLite)", "FastAPI Central Service"],
        index=0,
        help="Standalone runs locally on laptop with zero external dependencies. FastAPI connects to http://localhost:8000.",
    )
    ui_mode = "STANDALONE" if "Standalone" in mode_selection else "API"

    data_service = DataService(mode=ui_mode)
    sys_info = data_service.get_system_info()

    st.markdown("---")
    st.markdown("### 🧭 War-Room Views")
    active_view = st.radio(
        "Select Operating Console:",
        options=[
            "1. 🛡️ Scenario & Privacy Boundary Inspector",
            "2. ⚖️ Nodal Officer War-Room Desk",
            "3. 📜 Vernacular Notice & RBI SLA Desk",
            "4. 🧪 Evaluation & Governance Laboratory",
        ],
        index=0,
    )

    st.markdown("---")
    st.markdown("### ⚙️ System Telemetry")
    st.markdown(f"""
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 12px; font-size: 12px;">
        <div style="margin-bottom: 6px;"><b>Run ID:</b> <code>{sys_info.run_id}</code></div>
        <div style="margin-bottom: 6px;"><b>Model Version:</b> <code>{sys_info.model_version.split()[0]}</code></div>
        <div style="margin-bottom: 6px;"><b>Feature Engine:</b> <code>{sys_info.feature_version}</code></div>
        <div style="margin-bottom: 6px;"><b>Feed Status:</b> {sys_info.feed_freshness}</div>
        <div style="margin-bottom: 6px;"><b>Central Graph:</b> {sys_info.total_edges_central:,} edges</div>
        <div><b>Bank Network:</b> {len(sys_info.participating_banks)}/{len(sys_info.participating_banks) + len(sys_info.unjoined_banks)} participating</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.caption(
        "🏛️ **Statutory Mandate:** Adherence to PMLA Section 12AA, RBI Master Directions, "
        "and DPDP Act 2023. Automated freezing prohibited under Article 14 of the Constitution."
    )


# -----------------------------------------------------------------------------
# 4. View Routing
# -----------------------------------------------------------------------------
if active_view.startswith("1."):
    render_view1(data_service)

elif active_view.startswith("2."):
    st.markdown("""
    <div style="margin-bottom: 24px;">
        <h2 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 700;">
            ⚖️ Nodal Officer War-Room Desk
        </h2>
        <p style="margin: 4px 0 0 0; color: #475569; font-size: 15px;">
            Case triage console, signed feature contributions (SHAP-style linear additive weights), and human action logs.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.info("📌 **Scheduled for Phase 18 (Days 21–22):** Interactive case dossier, linked-token subgraph visualization, signed feature decomposition ($+V_p, +Z_{\\text{dormancy}}, -M_{\\text{local}}$), and officer concurrence/disagreement audit logging.")

elif active_view.startswith("3."):
    st.markdown("""
    <div style="margin-bottom: 24px;">
        <h2 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 700;">
            📜 Vernacular Notice & RBI SLA Desk
        </h2>
        <p style="margin: 4px 0 0 0; color: #475569; font-size: 15px;">
            Multilingual customer advisory generator (EN/BN/HI), proportional lien math, and cumulative 60-day statutory clocks.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.info("📌 **Scheduled for Phase 18 (Day 23):** Real-time vernacular letter rendering, surgical disputed lien display (preserving everyday livelihood funds), and automated NCRP/STR JSON export marked 'SYNTHETIC - NOT FOR FILING'.")

elif active_view.startswith("4."):
    st.markdown("""
    <div style="margin-bottom: 24px;">
        <h2 style="margin: 0; color: #0F172A; font-size: 26px; font-weight: 700;">
            🧪 Evaluation & Governance Laboratory
        </h2>
        <p style="margin: 4px 0 0 0; color: #475569; font-size: 15px;">
            Empirical validation metrics across PRD Pillars 1, 2, and 3: Detection, Fairness, and Privacy.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.info("📌 **Scheduled for Phase 18 (Day 24):** Interactive threshold controls ($p \\ge 0.85$), Platt/Isotonic calibration curves, Durga Puja stress tests (0.0% false priority alerts), and emergency revocation latency monitors.")
