"""CHAKRA-DPI Nodal Officer War-Room Dashboard (Streamlit).

Main entrypoint and navigation shell:
1. Persistent top banner on EVERY page:
   "ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions."
   with prototype tag: "Synthetic data prototype / not an official system".
2. Institutional sidebar: run telemetry, feed status, operating mode switch, and statutory reference.
3. Multi-page router:
   - View 1: 🛡️ Scenario & Privacy Boundary Inspector
   - View 2: ⚖️ Nodal Officer War-Room Desk
   - View 3: 📜 Vernacular Notice & RBI SLA Desk
   - View 4: 🧪 Evaluation & Governance Laboratory
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure repository root is on sys.path for standalone execution without PYTHONPATH
_repo_root = str(Path(__file__).resolve().parents[1])
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

import streamlit as st

from ui.data_service import DataService
from ui.styles import THEME_CSS, render_scroll_to_top_if_needed
from ui.components.aws_status import render_aws_cloud_status
from ui.views.view1_privacy import render_view1
from ui.views.view2_war_room import render_view2
from ui.views.view3_notices import render_view3
from ui.views.view4_eval_lab import render_view4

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

# Inject single unified institutional stylesheet
st.markdown(THEME_CSS, unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# 2. Persistent Top Advisory Banner (Mandatory on EVERY page)
# -----------------------------------------------------------------------------
st.markdown("""
<div class="chakra-advisory-banner">
    <div class="chakra-advisory-banner-text">
        ⚠️ ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions.
    </div>
    <div class="chakra-prototype-tag">
        Synthetic data prototype / not an official system
    </div>
</div>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# 3. Sidebar Router & Telemetry Controls
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("""
    <div class="sidebar-brand-box">
        <div class="sidebar-title">🛡️ CHAKRA-DPI</div>
        <div class="sidebar-subtitle">Cross-Bank Fraud Risk Telemetry & Governance Desk</div>
    </div>
    """, unsafe_allow_html=True)

    # Operating Mode Toggle: Standalone vs FastAPI
    mode_selection = st.radio(
        "Operating Architecture:",
        options=["Standalone (Direct SQLite)", "FastAPI Central Service"],
        index=0,
        help="Standalone runs locally with zero external dependencies. FastAPI connects to http://localhost:8000.",
    )
    ui_mode = "STANDALONE" if "Standalone" in mode_selection else "API"

    base_data_dir = os.environ.get("CHAKRA_DATA_DIR", "data")
    data_service = DataService(base_data_dir=base_data_dir, mode=ui_mode)
    sys_info = data_service.get_system_info()

    st.markdown("---")
    st.markdown("### 🧭 Operating Consoles")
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
    <div class="sidebar-telemetry-box">
        <div style="margin-bottom: 5px;"><b>Run ID:</b> <code>{sys_info.run_id}</code></div>
        <div style="margin-bottom: 5px;"><b>Model Version:</b> <code>{sys_info.model_version.split()[0]}</code></div>
        <div style="margin-bottom: 5px;"><b>Feature Engine:</b> <code>{sys_info.feature_version}</code></div>
        <div style="margin-bottom: 5px;"><b>Feed Status:</b> {sys_info.feed_freshness}</div>
        <div style="margin-bottom: 5px;"><b>Central Graph:</b> {sys_info.total_edges_central:,} edges</div>
        <div style="margin-bottom: 5px;"><b>Network Coverage:</b> {len(sys_info.participating_banks)}/{len(sys_info.participating_banks) + len(sys_info.unjoined_banks)} banks participating</div>
        {"<div style='margin-top: 6px;'><span style='color: #B45309; font-weight: 700;'>🔑 Demo keys: deterministic, not for production</span></div>" if sys_info.deterministic_demo_keys else ""}
    </div>
    """, unsafe_allow_html=True)

    render_aws_cloud_status()

    st.markdown("---")
    st.caption(
        "🏛️ **Statutory Context (reference - needs legal review):** Proportional remedies and human-in-the-loop review "
        "(reference: PMLA Section 12AA, RBI Master Directions, DPDP Act 2023). Automated freezing prohibited."
    )


# -----------------------------------------------------------------------------
# 4. View Routing & Top-of-Page Scroll Handling
# -----------------------------------------------------------------------------
render_scroll_to_top_if_needed(active_view)

if active_view.startswith("1."):
    render_view1(data_service)

elif active_view.startswith("2."):
    render_view2(data_service)

elif active_view.startswith("3."):
    render_view3(data_service)

elif active_view.startswith("4."):
    render_view4(data_service)
