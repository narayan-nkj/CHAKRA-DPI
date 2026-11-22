"""Smoke test suite for CHAKRA-DPI Streamlit UI.

Uses streamlit.testing.v1.AppTest to verify:
1. Page loads without exceptions and displays persistent advisory banner.
2. Scenario switching (Konnagar, Smurfing, Durga Puja, Unjoined Leakage).
3. Live Zero-PII Leakage Audit button execution and pass verification.
4. Ephemeral Key Rotation & Overlap Inspector toggle.
5. Multi-view router navigation across Views 1–4.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest


def test_ui_app_loads_without_exceptions():
    """Verify ui/app.py initializes cleanly with the mandatory top advisory banner."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    assert not at.exception, f"App raised unhandled exception: {at.exception}"

    # Verify persistent advisory banner text exists in markdown
    banner_found = False
    for md in at.markdown:
        if "ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions." in md.value:
            banner_found = True
            break
    assert banner_found, "MANDATORY STATUTORY BANNER MISSING from UI!"


def test_ui_scenario_switching():
    """Verify switching between operational scenarios in View 1."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    assert not at.exception

    # Locate scenario selector selectbox
    selector = at.selectbox(key="view1_scenario_selector")
    assert selector is not None

    # Switch to smurfing scenario
    selector.select("smurfing").run()
    assert not at.exception

    # Switch to Durga Puja festival surge
    selector.select("durga_puja").run()
    assert not at.exception

    # Switch to unjoined leakage
    selector.select("unjoined_leakage").run()
    assert not at.exception


def test_ui_key_rotation_toggle():
    """Verify the key rotation and sliding overlap demo toggle operates without exception."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    # Find the key rotation toggle
    toggles = at.toggle
    assert len(toggles) > 0

    rot_toggle = toggles[0]
    rot_toggle.set_value(True).run()
    assert not at.exception

    # Verify metric cards appeared (e.g. 0.0% String Collision)
    metrics = [m.label for m in at.metric]
    assert "Token String Collision" in metrics
    assert "24h Dual-Key Overlap" in metrics


def test_ui_pii_audit_button_click():
    """Verify clicking the live Zero-PII Leakage Audit executes and verifies pass."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    # Find the audit button
    buttons = at.button
    assert len(buttons) > 0

    audit_btn = [b for b in buttons if "Zero-PII" in b.label][0]
    audit_btn.click().run()

    assert not at.exception

    # Verify pass metrics appeared
    metric_labels = [m.label for m in at.metric]
    assert "Banks Audited" in metric_labels
    assert "Raw Account Leaks" in metric_labels
    assert "Customer Name Leaks" in metric_labels


def test_ui_multi_page_navigation():
    """Verify sidebar router can navigate to all 4 war-room views."""
    views = [
        "1. 🛡️ Scenario & Privacy Boundary Inspector",
        "2. ⚖️ Nodal Officer War-Room Desk",
        "3. 📜 Vernacular Notice & RBI SLA Desk",
        "4. 🧪 Evaluation & Governance Laboratory",
    ]

    for view_label in views:
        at = AppTest.from_file("ui/app.py", default_timeout=30.0)
        at.run()
        view_router = at.sidebar.radio[1]
        view_router.set_value(view_label).run()
        assert not at.exception, f"Navigation to '{view_label}' failed with exception: {at.exception}"
        # Ensure mandatory advisory banner remains persistent on EVERY page
        banner_present = any(
            "ADVISORY ONLY - SYNTHETIC DATA" in md.value for md in at.markdown
        )
        assert banner_present, f"Mandatory banner disappeared when navigating to {view_label}!"


def test_ui_proportionality_calculator_known_inputs_outputs():
    """Verify that known inputs to the proportionality calculator produce exact expected outputs."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    # Navigate to View 2
    view_router = at.sidebar.radio[1]
    view_router.set_value("2. ⚖️ Nodal Officer War-Room Desk").run()
    assert not at.exception

    # Locate inputs
    balance_input = at.number_input(key="calc_balance_input")
    disputed_input = at.number_input(key="calc_disputed_input")
    proposed_input = at.number_input(key="calc_proposed_input")
    tier_select = at.selectbox(key="calc_tier_select")

    # Set known inputs: balance=85,000, disputed=2,500, proposed=2,500
    balance_input.set_value(85000.0)
    disputed_input.set_value(2500.0)
    proposed_input.set_value(2500.0)
    tier_select.select("Kirana / Micro-Merchant (Tier 1)").run()

    assert not at.exception

    # Verify output metrics
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Unrestricted Livelihood Balance"] == "₹82,500.00"
    assert metrics["Surgical Disputed Lien"] == "₹2,500.00"
    assert metrics["Balance Affected Ratio"] == "2.94%"
    assert metrics["Legacy Blanket Freeze Contrast"] == "₹85,000.00"

    # Verify risk band status label is displayed
    markdown_text = " ".join(md.value for md in at.markdown)
    assert "CALIBRATED_UNVERIFIED_ADVISORY_ONLY" in markdown_text or "UNCALIBRATED" in markdown_text

    # Verify constitutional safeguard note is displayed
    assert "The human compliance officer, not the algorithm, determines all legal and banking actions." in markdown_text
    assert "A blanket freeze (100% balance restriction) is" in markdown_text
    assert "NOT what CHAKRA-DPI recommends" in markdown_text


def test_ui_proportionality_calculator_warnings():
    """Verify proportionality warning triggers when proposed hold exceeds disputed flow."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    # Navigate to View 2
    view_router = at.sidebar.radio[1]
    view_router.set_value("2. ⚖️ Nodal Officer War-Room Desk").run()
    assert not at.exception

    # Trigger over-restriction: dispute ₹2,500 but propose ₹10,000 hold (+300%)
    disputed_input = at.number_input(key="calc_disputed_input")
    proposed_input = at.number_input(key="calc_proposed_input")

    disputed_input.set_value(2500.0)
    proposed_input.set_value(10000.0).run()

    assert not at.exception

    # Verify error alert banner was rendered
    assert len(at.error) > 0
    error_text = " ".join(e.value for e in at.error)
    assert "Proportionality Violation Warning" in error_text
    assert "exceeds disputed illicit flow" in error_text


def test_ui_officer_review_submission():
    """Verify officer can submit a review determination and commit to hash-chained ledger."""
    at = AppTest.from_file("ui/app.py", default_timeout=30.0)
    at.run()

    # Navigate to View 2
    view_router = at.sidebar.radio[1]
    view_router.set_value("2. ⚖️ Nodal Officer War-Room Desk").run()
    assert not at.exception

    # Find the commit button
    buttons = [b for b in at.button if "Commit Officer Review Decision" in b.label]
    assert len(buttons) > 0

    commit_btn = buttons[0]
    commit_btn.click().run()

    assert not at.exception
    assert len(at.success) > 0
    success_text = " ".join(s.value for s in at.success)
    assert "DECISION COMMITTED TO AUDIT LEDGER" in success_text
