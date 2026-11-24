"""Institutional Design System Styles for CHAKRA-DPI.

Defines the enterprise institutional CSS theme and reusable HTML components:
- Color palette: Institutional Navy, Deep Slate, Subtle Border, Crisp Surfaces.
- Color-blind-safe text+badge badges (PRIORITY, ADDITIONAL_REVIEW, NO_ELEVATED_ALERT).
- Page header component with breadcrumb, one-line purpose, and "How to read this screen" guide.
- Metric cards, table styling, and persistent disclaimer banners.
"""

from __future__ import annotations
import html

# Palette constants
PALETTE = {
    "bg": "#F4F6F9",
    "surface": "#FFFFFF",
    "surface_secondary": "#F8FAFC",
    "text": "#172536",
    "text_secondary": "#64748B",
    "navy": "#17365D",
    "deep_navy": "#10243B",
    "accent": "#245EA8",
    "border": "#DFE5EC",
    "border_subtle": "#E2E8F0",
    "warning_bg": "#FEF3C7",
    "warning_border": "#F59E0B",
    "warning_text": "#92400E",
    "info_bg": "#EFF6FF",
    "info_border": "#BFDBFE",
    "info_text": "#1E40AF",
    "danger_bg": "#FEF2F2",
    "danger_border": "#EF4444",
    "danger_text": "#991B1B",
    "success_bg": "#F0FDF4",
    "success_border": "#22C55E",
    "success_text": "#166534",
}

THEME_CSS = """
<style>
    /* System font stack & base backgrounds */
    html, body, [class*="css"], .stApp {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif, "Apple Color Emoji", "Segoe UI Emoji";
        color: #172536;
        background-color: #F4F6F9;
    }

    /* Streamlit block container padding */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        padding-left: 2rem;
        padding-right: 2rem;
        max-width: 1300px;
    }

    /* Top persistent advisory banner */
    .chakra-advisory-banner {
        background-color: #FEF3C7;
        border: 1px solid #F59E0B;
        border-left: 4px solid #D97706;
        border-radius: 6px;
        padding: 10px 16px;
        margin-bottom: 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
    }
    .chakra-advisory-banner-text {
        color: #92400E;
        font-weight: 700;
        font-size: 13.5px;
        letter-spacing: 0.3px;
        line-height: 1.4;
    }
    .chakra-prototype-tag {
        background-color: #FFFBEB;
        border: 1px solid #FCD34D;
        color: #78350F;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        padding: 3px 8px;
        border-radius: 4px;
        white-space: nowrap;
        letter-spacing: 0.4px;
    }

    /* Header component */
    .chakra-header {
        background-color: #FFFFFF;
        border: 1px solid #DFE5EC;
        border-radius: 8px;
        padding: 18px 22px;
        margin-bottom: 20px;
        box-shadow: 0 1px 3px rgba(16, 36, 59, 0.04);
    }
    .chakra-breadcrumb {
        font-size: 11.5px;
        text-transform: uppercase;
        font-weight: 700;
        letter-spacing: 0.8px;
        color: #245EA8;
        margin-bottom: 4px;
    }
    .chakra-title {
        font-size: 24px;
        font-weight: 800;
        color: #10243B;
        letter-spacing: -0.4px;
        margin: 0 0 6px 0;
        line-height: 1.25;
    }
    .chakra-purpose {
        font-size: 14px;
        color: #334155;
        margin: 0 0 10px 0;
        line-height: 1.45;
    }
    .chakra-guide {
        background-color: #F8FAFC;
        border-left: 3px solid #245EA8;
        padding: 8px 12px;
        border-radius: 0 4px 4px 0;
        font-size: 12.5px;
        color: #475569;
        margin: 0;
        line-height: 1.4;
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #DFE5EC;
    }
    .sidebar-brand-box {
        padding: 12px 4px 16px 4px;
        border-bottom: 1px solid #DFE5EC;
        margin-bottom: 16px;
    }
    .sidebar-title {
        font-size: 20px;
        font-weight: 800;
        color: #10243B;
        letter-spacing: -0.5px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .sidebar-subtitle {
        font-size: 11.5px;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.4px;
        margin-top: 3px;
    }
    .sidebar-telemetry-box {
        background-color: #F8FAFC;
        border: 1px solid #DFE5EC;
        border-radius: 6px;
        padding: 12px;
        font-size: 12px;
        color: #334155;
        line-height: 1.5;
    }

    /* Metric tiles */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #DFE5EC;
        border-radius: 6px;
        padding: 12px 14px;
        box-shadow: 0 1px 2px rgba(16, 36, 59, 0.03);
    }
    div[data-testid="stMetricLabel"] {
        color: #64748B;
        font-weight: 600;
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.3px;
    }
    div[data-testid="stMetricValue"] {
        color: #10243B;
        font-weight: 800;
        font-size: 20px;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }

    /* Standard container borders */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #DFE5EC !important;
        background-color: #FFFFFF;
        border-radius: 6px;
    }

    /* Badges */
    .badge-priority {
        background-color: #FEF2F2;
        border: 1px solid #EF4444;
        color: #991B1B;
        padding: 3px 8px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 11.5px;
        letter-spacing: 0.4px;
    }
    .badge-review {
        background-color: #FEF3C7;
        border: 1px solid #F59E0B;
        color: #92400E;
        padding: 3px 8px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 11.5px;
        letter-spacing: 0.4px;
    }
    .badge-clear {
        background-color: #F0FDF4;
        border: 1px solid #22C55E;
        color: #166534;
        padding: 3px 8px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 11.5px;
        letter-spacing: 0.4px;
    }

    /* Monospace elements */
    code, pre {
        font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace !important;
    }
</style>
"""


def render_page_header(breadcrumb: str, title: str, purpose: str, guide: str) -> str:
    """Return HTML string for consistent enterprise page header."""
    b = html.escape(breadcrumb)
    t = html.escape(title)
    p = html.escape(purpose)
    g = html.escape(guide)
    return f"""
    <div class="chakra-header">
        <div class="chakra-breadcrumb">{b}</div>
        <h1 class="chakra-title">{t}</h1>
        <div class="chakra-purpose">{p}</div>
        <div class="chakra-guide"><b>How to read this screen:</b> {g}</div>
    </div>
    """
