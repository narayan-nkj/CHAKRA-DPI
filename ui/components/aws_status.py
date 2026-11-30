"""UI Sidebar Component: AWS Cloud Status Badge & Telemetry.

Provides:
- "AWS: not configured (local mode)" badge when disabled.
- "AWS: Connected" or "AWS: Local Fallback" badges when enabled.
- Cloud telemetry: region, shortened bucket name, outbox pending count, KMS mode,
  last synced audit receipt hash, and last sync timestamp.
- Cryptographic cloud archive chain verification trigger.
"""

from __future__ import annotations

import html
import streamlit as st
from typing import Optional

from src.aws_sync import AwsSync, AwsStatus


def shorten_bucket_name(bucket: str, max_len: int = 18) -> str:
    """Shorten bucket name for clean sidebar display with full name in tooltip."""
    if not bucket:
        return "none"
    if len(bucket) <= max_len:
        return bucket
    half = max(4, (max_len - 3) // 2)
    return f"{bucket[:half]}...{bucket[-half:]}"


def render_aws_cloud_status(active_case_id: Optional[str] = None) -> None:
    """Render the AWS Cloud Status badge and telemetry in the sidebar."""
    st.markdown("---")
    st.markdown("### ☁️ AWS Cloud Status")

    try:
        sync = AwsSync.get_instance()
        status = sync.get_status()
    except Exception:
        status = None

    if status is None or not status.enabled:
        st.markdown(
            """
            <div style="background-color: #F3F4F6; border: 1px solid #D1D5DB; border-radius: 6px; padding: 8px 12px; margin-bottom: 8px;">
                <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background-color: #6B7280; margin-right: 6px;"></span>
                <span style="font-weight: 700; color: #374151;">AWS: not configured (local mode)</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("Running entirely offline. S3 archival and KMS are optional.")
        return

    # AWS is enabled: determine mode badge color and title
    if status.mode == "CONNECTED":
        badge_bg = "#DEF7EC"
        badge_border = "#31C48D"
        badge_dot = "#0E9F6E"
        badge_text = "#03543F"
        mode_label = "AWS: Connected"
    else:
        badge_bg = "#FEF08A"
        badge_border = "#EAB308"
        badge_dot = "#CA8A04"
        badge_text = "#713F12"
        mode_label = "AWS: Local Fallback"

    short_bucket = shorten_bucket_name(status.bucket)
    escaped_full_bucket = html.escape(status.bucket)

    kms_label = "AWS KMS (AES-256)" if status.use_kms else "Local Mock HSM"
    sync_status = "Up to date" if status.pending_outbox_count == 0 else f"{status.pending_outbox_count} receipt(s) pending"

    hash_display = "None"
    if status.last_audit_hash and len(status.last_audit_hash) >= 14:
        hash_display = f"{status.last_audit_hash[:8]}...{status.last_audit_hash[-6:]}"
    elif status.last_audit_hash:
        hash_display = status.last_audit_hash

    sync_time_display = status.last_sync_time or "Never"

    st.markdown(
        f"""
        <div style="background-color: {badge_bg}; border: 1px solid {badge_border}; border-radius: 6px; padding: 8px 12px; margin-bottom: 8px;">
            <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background-color: {badge_dot}; margin-right: 6px;"></span>
            <span style="font-weight: 700; color: {badge_text};">{mode_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="sidebar-telemetry-box" style="font-size: 0.82rem;">
            <div style="margin-bottom: 4px;"><b>Region:</b> <code>{html.escape(status.region)}</code></div>
            <div style="margin-bottom: 4px;" title="{escaped_full_bucket}"><b>S3 Bucket:</b> <code>{html.escape(short_bucket)}</code></div>
            <div style="margin-bottom: 4px;"><b>S3 Sync:</b> {html.escape(sync_status)}</div>
            <div style="margin-bottom: 4px;"><b>Key Mgmt:</b> {html.escape(kms_label)}</div>
            <div style="margin-bottom: 4px;"><b>Last Cloud Hash:</b> <code>{html.escape(hash_display)}</code></div>
            <div style="margin-bottom: 4px;"><b>Last Sync:</b> {html.escape(sync_time_display)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Cloud Archive Verifier", expanded=False):
        target_case = st.text_input(
            "Case ID to verify:",
            value=active_case_id or "CASE-2026-TEST-001",
            key="aws_verify_case_input",
        )
        if st.button("Verify cloud archive", key="btn_verify_cloud_archive"):
            with st.spinner("Cryptographically verifying S3 hash chain..."):
                try:
                    from scripts.aws_verify_archive import verify_s3_audit_chain
                    exit_code, report = verify_s3_audit_chain(
                        case_id=target_case.strip(),
                        bucket=status.bucket,
                        region=status.region,
                    )
                    if exit_code == 0:
                        st.success("Cloud audit chain VALID & verified!")
                    elif exit_code == 1:
                        st.error("Audit chain integrity ERROR / mismatch!")
                    else:
                        st.warning("AWS unreachable / credentials missing.")
                    st.code(report, language="text")
                except Exception as exc:
                    st.error(f"Verification call failed: {exc}")
