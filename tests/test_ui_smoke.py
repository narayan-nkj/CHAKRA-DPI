"""Smoke test suite for CHAKRA-DPI Streamlit UI.

Uses streamlit.testing.v1.AppTest to verify:
1. Page loads without exceptions and displays persistent advisory banner.
2. Scenario switching (Konnagar, Smurfing, Durga Puja, Unjoined Leakage).
3. Live Zero-PII Leakage Audit button execution and pass verification.
4. Ephemeral Key Rotation & Overlap Inspector toggle.
5. Multi-view router navigation across Views 1–4.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sqlite3
import pytest
from streamlit.testing.v1 import AppTest

from src.compliance.audit_ledger import AuditLedger

APP_PATH = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


def test_ui_app_loads_without_exceptions():
    """Verify ui/app.py initializes cleanly with the mandatory top advisory banner and prototype tag."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    assert not at.exception, f"App raised unhandled exception: {at.exception}"

    # Verify persistent advisory banner text and prototype tag exist in markdown
    banner_found = False
    tag_found = False
    for md in at.markdown:
        if "ADVISORY ONLY - SYNTHETIC DATA - Human officers make all decisions." in md.value:
            banner_found = True
        if "Synthetic data prototype / not an official system" in md.value:
            tag_found = True
    assert banner_found, "MANDATORY STATUTORY BANNER MISSING from UI!"
    assert tag_found, "MANDATORY PROTOTYPE TAG MISSING from UI!"


def test_ui_html_table_renderer_unit():
    """Verify render_html_table correctly escapes HTML, applies alignment, and preserves hover titles."""
    from ui.components.tables import render_html_table

    cols = [
        {"key": "col1", "label": "Account <Tag>", "width": "50%", "align": "left", "monospace": True},
        {"key": "col2", "label": "Amount (INR)", "width": "50%", "align": "right"},
    ]
    rows = [
        {
            "col1": {"display": "ACC..0042", "full": "ACC_BANK_A_000042 & Special"},
            "col2": {"display": "₹5,00,000.00", "full": "₹5,00,000.00"},
        }
    ]
    tbl_html = render_html_table(cols, rows, table_id="test_table")

    assert "table-layout: fixed" in tbl_html
    assert 'id="test_table"' in tbl_html
    assert "Account &lt;Tag&gt;" in tbl_html  # Header escaped
    assert 'text-align: right' in tbl_html     # Numeric right-aligned
    assert 'title="ACC_BANK_A_000042 &amp; Special"' in tbl_html  # Full value in title attribute
    assert "ACC..0042" in tbl_html            # Display value rendered
    assert "₹5,00,000.00" in tbl_html         # Full amount rendered


def test_ui_view1_dual_pane_compact_tables():
    """Verify View 1 renders compact, unclipped HTML dual-pane tables with full expander fallback."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Markdown elements must contain our custom HTML tables
    md_text = " ".join(md.value for md in at.markdown)
    assert 'id="tbl_bank_local"' in md_text
    assert 'id="tbl_central_relay"' in md_text
    assert "table-layout: fixed" in md_text
    assert "Txn" in md_text
    assert "Amount (INR)" in md_text
    assert "Src Token" in md_text
    assert "w(e)=log(1+Amt)" in md_text


def test_ui_scenario_switching():
    """Verify switching between operational scenarios in View 1."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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
        at = AppTest.from_file(APP_PATH, default_timeout=30.0)
        at.run()
        view_router = at.sidebar.radio[1]
        view_router.set_value(view_label).run()
        assert not at.exception, f"Navigation to '{view_label}' failed with exception: {at.exception}"
        # Ensure mandatory advisory banner and prototype tag remain persistent on EVERY page
        banner_present = any(
            "ADVISORY ONLY - SYNTHETIC DATA" in md.value for md in at.markdown
        )
        tag_present = any(
            "Synthetic data prototype / not an official system" in md.value for md in at.markdown
        )
        assert banner_present, f"Mandatory banner disappeared when navigating to {view_label}!"
        assert tag_present, f"Mandatory prototype tag disappeared when navigating to {view_label}!"


def test_ui_view2_feature_contributions_sign_fidelity():
    """Verify feature contributions follow sign fidelity for protective vs risk-raising cases."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 2
    view_router = at.sidebar.radio[1]
    view_router.set_value("2. ⚖️ Nodal Officer War-Room Desk").run()
    assert not at.exception

    # Select case SYN-0004 (m_local = 0.1534, contribution = +0.1115, raises risk)
    case_selector = at.selectbox(key="war_room_case_selector")
    assert case_selector is not None
    if "SYN-0004" in case_selector.options:
        case_selector.select("SYN-0004").run()
    assert not at.exception

    metrics_04 = {m.label: m.delta for m in at.metric}
    assert "Merchant Stability (M_local)" in metrics_04
    assert "Raises risk" in metrics_04["Merchant Stability (M_local)"]
    assert "+" in metrics_04["Merchant Stability (M_local)"]

    # Select case SYN-0003 or SYN-0002 (m_local contribution is negative, should show Protective)
    case_selector = at.selectbox(key="war_room_case_selector")
    assert case_selector is not None
    case_selector.select("SYN-0003").run()
    assert not at.exception

    metrics_03 = {m.label: m.delta for m in at.metric}
    assert "Merchant Stability (M_local)" in metrics_03
    assert "Protective" in metrics_03["Merchant Stability (M_local)"]
    assert "-" in metrics_03["Merchant Stability (M_local)"]


def test_ui_view2_downloadable_dossier_buttons():
    """Verify that View 2 renders structured anomaly dossier download buttons for JSON and CSV."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 2
    view_router = at.sidebar.radio[1]
    view_router.set_value("2. ⚖️ Nodal Officer War-Room Desk").run()
    assert not at.exception

    # Locate download buttons
    download_labels = [
        e.proto.label for e in at if hasattr(e, "proto") and hasattr(e.proto, "url")
    ]
    assert any("JSON" in label for label in download_labels)
    assert any("CSV" in label for label in download_labels)


def test_ui_proportionality_calculator_known_inputs_outputs():
    """Verify that known inputs to the proportionality calculator produce exact expected outputs."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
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


def test_ui_view3_loads_and_lien_math():
    """Verify View 3 loads with surgical proportional lien panel showing expected math."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 3
    view_router = at.sidebar.radio[1]
    view_router.set_value("3. 📜 Vernacular Notice & RBI SLA Desk").run()
    assert not at.exception

    # Check metric outputs for default values (₹85,000 balance, ₹2,500 disputed lien)
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Total Ledger Balance"] == "₹85,000.00"
    assert metrics["Surgical Disputed Lien"] == "₹2,500.00"
    assert metrics["Unrestricted Livelihood Fund"] == "₹82,500.00"

    # Verify display-only constitutional note is present
    md_text = " ".join(md.value for md in at.markdown)
    assert "DISPLAY ONLY — NO SYSTEM LIEN" in md_text
    assert "never executes automated account freezes or liens" in md_text


def test_ui_view3_language_switching():
    """Verify live vernacular toggle renders Bengali and Hindi scripts with legal disclaimers."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 3
    view_router = at.sidebar.radio[1]
    view_router.set_value("3. 📜 Vernacular Notice & RBI SLA Desk").run()
    assert not at.exception

    lang_radio = at.radio(key="view3_language_toggle")
    assert lang_radio is not None

    # Switch to Bengali
    lang_radio.set_value("বাংলা (Bengali - BN)").run()
    assert not at.exception

    md_text_bn = " ".join(md.value for md in at.markdown)
    # Check for Bengali script and legal warning
    assert "সাময়িক" in md_text_bn or "প্রিয় গ্রাহক" in md_text_bn
    assert "MANDATORY LEGAL DISCLAIMER" in " ".join(w.value for w in at.warning)

    # Switch to Hindi
    lang_radio.set_value("हिन्दी (Hindi - HI)").run()
    assert not at.exception

    md_text_hi = " ".join(md.value for md in at.markdown)
    # Check for Devanagari script and legal warning
    assert "विवादित" in md_text_hi or "प्रिय खाताधारक" in md_text_hi
    assert "MANDATORY LEGAL DISCLAIMER" in " ".join(w.value for w in at.warning)

    # Switch back to English
    lang_radio.set_value("English (EN)").run()
    assert not at.exception

    md_text_en = " ".join(md.value for md in at.markdown)
    assert "ADVISORY NOTICE CONCERNING PROVISIONAL DISPUTED TRANSACTION LIEN" in md_text_en


def test_ui_view3_timeline_simulation():
    """Verify fast-forwarding the SLA simulation slider updates statutory milestones."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 3
    view_router = at.sidebar.radio[1]
    view_router.set_value("3. 📜 Vernacular Notice & RBI SLA Desk").run()
    assert not at.exception

    slider = at.slider(key="view3_sim_slider")
    assert slider is not None

    # Day 0: Initially within customer window
    md_text_d0 = " ".join(md.value for md in at.markdown)
    assert "STAGE 1: WITHIN CUSTOMER WINDOW" in md_text_d0

    # Fast forward to Day 25: within bank window
    slider.set_value(25).run()
    assert not at.exception
    md_text_d25 = " ".join(md.value for md in at.markdown)
    assert "STAGE 2: WITHIN BANK DECISION WINDOW" in md_text_d25

    # Fast forward to Day 45: within LEA window
    slider.set_value(45).run()
    assert not at.exception
    md_text_d45 = " ".join(md.value for md in at.markdown)
    assert "STAGE 3: WITHIN LEA HARD STATUTORY WINDOW" in md_text_d45

    # Fast forward to Day 65: expired / overdue
    slider.set_value(65).run()
    assert not at.exception
    md_text_d65 = " ".join(md.value for md in at.markdown)
    assert "STAGE 4: STATUTORY HARD CAP EXPIRED" in md_text_d65


def test_ui_view3_exports_and_watermarks():
    """Verify export buttons provide notice text, HTML, and synthetic JSON with watermarks."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 3
    view_router = at.sidebar.radio[1]
    view_router.set_value("3. 📜 Vernacular Notice & RBI SLA Desk").run()
    assert not at.exception

    # Check download buttons via at.get("download_button")
    download_buttons = at.get("download_button")
    assert len(download_buttons) == 4
    labels = [b.proto.label for b in download_buttons]
    assert any("Customer Notice (.txt)" in lbl for lbl in labels)
    assert any("Customer Notice (.html)" in lbl for lbl in labels)
    assert any("FIU-IND STR (JSON)" in lbl for lbl in labels)
    assert any("NCRP Incident (JSON)" in lbl for lbl in labels)

    # Check that generated export payloads carry "SYNTHETIC - NOT FOR FILING" marker
    from ui.data_service import DataService
    ds = DataService()
    fiu_str = ds.generate_fiu_str_json(
        case_id="SYN-0042",
        target_token="tok_test",
        score_p=0.94,
        score_band="PRIORITY",
        disputed_amount_inr=2500.0,
    )
    assert "SYNTHETIC - NOT FOR FILING" in fiu_str

    ncrp_json = ds.generate_ncrp_json(
        case_id="SYN-0042",
        target_token="tok_test",
        disputed_lien_inr=2500.0,
        unrestricted_balance_inr=82500.0,
    )
    assert "SYNTHETIC - NOT FOR FILING" in ncrp_json


def test_ui_view3_grievance_submission_and_hash_chain(tmp_path, monkeypatch):
    """Verify customer/officer grievance logging and cryptographic hash-chain verification."""
    # Isolate databases in temporary directory to prevent shared state side effects
    tmp_data = tmp_path / "data"
    shutil.copytree("data", tmp_data)
    monkeypatch.setenv("CHAKRA_DATA_DIR", str(tmp_data))
    audit_db = str(tmp_data / "audit" / "compliance_ledger.db")

    # Record baseline matching count before submission
    statement_submitted = "Customer provided valid tax invoice for local fabric order."
    with sqlite3.connect(audit_db) as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT count(*) FROM grievance_disagreement_log WHERE statement_text = ?",
            (statement_submitted,),
        )
        initial_matching_count = cur.fetchone()[0]

    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 3
    view_router = at.sidebar.radio[1]
    view_router.set_value("3. 📜 Vernacular Notice & RBI SLA Desk").run()
    assert not at.exception

    # Check hash chain verification status badge
    md_text = " ".join(md.value for md in at.markdown)
    assert "CRYPTOGRAPHIC HASH CHAIN VERIFIED" in md_text

    # Fill grievance form
    text_input = at.text_area(key="view3_grievance_text")
    text_input.set_value(statement_submitted).run()
    assert not at.exception

    # Click submit
    submit_btn = [b for b in at.button if "Commit Disagreement" in b.label][0]
    submit_btn.click().run()
    assert not at.exception

    # 1. Verify visible confirmation banner rendered after rerun
    assert len(at.success) > 0, "Expected at least 1 success banner after grievance submission"
    success_text = " ".join(s.value for s in at.success)
    assert "DISAGREEMENT COMMITTED TO AUDIT LEDGER" in success_text

    # 2. Verify new row was written to grievance_disagreement_log
    with sqlite3.connect(audit_db) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT count(*) FROM grievance_disagreement_log WHERE statement_text = ?",
            (statement_submitted,),
        )
        final_matching_count = cur.fetchone()[0]
        assert final_matching_count == initial_matching_count + 1, (
            f"Expected matching row count to increase from {initial_matching_count} to {initial_matching_count + 1}, got {final_matching_count}"
        )

        cur.execute(
            "SELECT entry_id, case_id, actor, statement_text, prev_hash, row_hash FROM grievance_disagreement_log WHERE statement_text = ? ORDER BY logged_at DESC LIMIT 1",
            (statement_submitted,),
        )
        latest_row = cur.fetchone()
        assert latest_row is not None
        assert latest_row["statement_text"] == statement_submitted
        assert latest_row["actor"] in ("CUSTOMER", "OFFICER")
        assert len(latest_row["row_hash"]) == 64
        assert len(latest_row["prev_hash"]) == 64

    # 3. Verify cryptographic hash chain integrity using AuditLedger
    ledger = AuditLedger(db_path=audit_db)
    is_valid, errors = ledger.verify_chain("grievance_disagreement_log")
    assert is_valid is True, f"Hash chain verification failed: {errors}"
    assert errors == []


def test_ui_view4_loads_and_governance_panel():
    """Verify View 4 loads cleanly with all constitutional governance guardrails and links."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    # Verify persistent banner remains
    md_text = " ".join(md.value for md in at.markdown)
    assert "ADVISORY ONLY - SYNTHETIC DATA" in md_text

    # Verify governance guardrails are enumerated
    assert "Constitutional Governance Guardrails" in md_text
    assert "Advisory Only (No Automated Action)" in md_text
    assert "Zero Real Citizen Data (Synthetic Only)" in md_text
    assert "No Protected Demographic Attributes" in md_text
    assert "Human-in-the-Loop Safeguards" in md_text
    assert "model_card.md" in md_text
    assert "privacy_notes.md" in md_text


def test_ui_view4_interactive_thresholds_and_inversion_warning():
    """Verify interactive threshold controls recompute metrics live and warn on inversion."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    # Locate threshold sliders
    pri_slider = at.slider(key="view4_priority_slider")
    rev_slider = at.slider(key="view4_review_slider")
    assert pri_slider is not None
    assert rev_slider is not None

    # Normal thresholds: priority = 0.85, review = 0.35
    metrics = {m.label: m.value for m in at.metric}
    assert "Priority Alert Volume" in metrics
    assert "Priority Precision" in metrics
    assert "Safe Accounts (No Alert)" in metrics
    # Priority precision at 0.85 should be 100.0%
    assert metrics["Priority Precision"] == "100.0%"

    # Trigger threshold inversion: priority = 0.50, review = 0.70
    pri_slider.set_value(0.50)
    rev_slider.set_value(0.70).run()
    assert not at.exception

    # Verify threshold inversion warning banner appeared
    assert len(at.error) > 0
    error_text = " ".join(e.value for e in at.error)
    assert "THRESHOLD INVERSION WARNING" in error_text


def test_ui_view4_calibration_metrics_and_diagram():
    """Verify reliability diagram and ECE values for Platt vs Isotonic vs Uncalibrated."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    metrics = {m.label: m.value for m in at.metric}
    assert "Raw Uncalibrated ECE" in metrics
    assert "Platt Scaled ECE (Chosen)" in metrics
    assert "Isotonic Regression ECE" in metrics
    assert "Brier Score (Platt)" in metrics

    # Platt ECE should be <= 5.0%
    platt_val = float(metrics["Platt Scaled ECE (Chosen)"].rstrip("%"))
    assert platt_val <= 5.0
    assert float(metrics["Raw Uncalibrated ECE"].rstrip("%")) > 5.0


def test_ui_view4_durga_puja_stress_test():
    """Verify merchant tier breakdown and festival volume stress test slider up to 15x."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    puja_slider = at.slider(key="view4_puja_mult_slider")
    assert puja_slider is not None

    # Test baseline 1x surge
    metrics = {m.label: m.value for m in at.metric}
    assert "False Priority Alerts at 1.0x Surge" in metrics
    assert metrics["False Priority Alerts at 1.0x Surge"] == "0 / 433"

    # Fast forward to 15x festival commercial surge
    puja_slider.set_value(15.0).run()
    assert not at.exception

    metrics_15x = {m.label: m.value for m in at.metric}
    assert "False Priority Alerts at 15.0x Surge" in metrics_15x
    assert metrics_15x["False Priority Alerts at 15.0x Surge"] == "0 / 433"


def test_ui_view4_crypto_and_cpu_benchmarks():
    """Verify HMAC overlap trade-off, PSI vs HMAC table, and CPU percentiles display."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    md_text = " ".join(md.value for md in at.markdown)
    assert "HMAC Key-Rotation Sliding Overlap Trade-Off" in md_text
    assert "Comparative Compute Lab: HMAC-SHA256 vs DH-PSI" in md_text
    assert "CPU Hardware Latency & Throughput Percentiles" in md_text

    # Verify CPU percentiles cards
    metrics = {m.label: m.value for m in at.metric}
    assert "Ingestion Throughput (50k Load)" in metrics
    assert "Node Query Latency (p95)" in metrics
    assert "In-Memory Graph Scoring Latency (CPU)" in metrics
    assert "Service API Latency (Warm p95)" in metrics
    assert "Emergency Revocation Latency (p95)" in metrics


def test_ui_view4_run_evaluation_button():
    """Verify evaluation orchestrator button is wired and present on View 4."""
    at = AppTest.from_file(APP_PATH, default_timeout=30.0)
    at.run()

    # Navigate to View 4
    view_router = at.sidebar.radio[1]
    view_router.set_value("4. 🧪 Evaluation & Governance Laboratory").run()
    assert not at.exception

    # Locate run evaluation button
    run_btn = at.button(key="view4_run_eval_btn")
    assert run_btn is not None
    assert "Run Full Evaluation Suite" in run_btn.label


