"""Institutional HTML Table Renderer for CHAKRA-DPI.

Renders crisp, fixed-layout HTML tables with:
- table-layout: fixed; width: 100%
- Explicit per-column widths (percentages summing to 100%)
- Aligned headers and cells (numeric right-aligned, text left-aligned)
- Full values in HTML title attribute on hover (zero data loss)
- HTML-escaping across all values (XSS-safe)
- Tabular numerals (tabular-nums) and clean institutional typography
- Zero horizontal scrollbar clipping
"""

from __future__ import annotations
import html
from typing import Any, Dict, List, Optional


def render_html_table(
    columns: List[Dict[str, Any]],
    rows: List[Dict[str, Any]],
    table_id: Optional[str] = None,
) -> str:
    """Render a fixed-layout institutional HTML table.

    Args:
        columns: List of dicts specifying:
            - 'key': string key in row dict
            - 'label': column header text
            - 'width': percentage string (e.g. '15%')
            - 'align': 'left' | 'right' | 'center' (default 'left')
            - 'monospace': bool (default False)
        rows: List of row dicts. Values may be str, int, float, or dict with
              'display' and 'full' values.
        table_id: Optional HTML ID attribute.

    Returns:
        HTML string suitable for st.markdown(..., unsafe_allow_html=True).
    """
    tbl_id_attr = f' id="{html.escape(table_id)}"' if table_id else ""
    
    # Build colgroup
    colgroup_parts = ['<colgroup>']
    for col in columns:
        w = col.get("width", "auto")
        colgroup_parts.append(f'<col style="width: {w};">')
    colgroup_parts.append('</colgroup>')
    colgroup_html = "".join(colgroup_parts)

    # Build thead
    thead_parts = ['<thead><tr>']
    for col in columns:
        label = html.escape(str(col.get("label", "")))
        align = col.get("align", "left")
        thead_parts.append(
            f'<th style="text-align: {align}; padding: 7px 8px; font-size: 11.5px; '
            f'font-weight: 700; color: #475569; border-bottom: 1px solid #CBD5E1; '
            f'background-color: #F8FAFC; text-transform: uppercase; letter-spacing: 0.3px; '
            f'white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{label}</th>'
        )
    thead_parts.append('</tr></thead>')
    thead_html = "".join(thead_parts)

    # Build tbody
    tbody_parts = ['<tbody>']
    for r_idx, r in enumerate(rows):
        bg = "#FFFFFF" if r_idx % 2 == 0 else "#F8FAFC"
        tbody_parts.append(f'<tr style="background-color: {bg}; border-bottom: 1px solid #E2E8F0;">')
        for col in columns:
            k = col.get("key", "")
            align = col.get("align", "left")
            is_mono = col.get("monospace", False)
            raw_val = r.get(k, "")

            if isinstance(raw_val, dict) and "display" in raw_val:
                disp_val = str(raw_val.get("display", ""))
                full_val = str(raw_val.get("full", disp_val))
            else:
                disp_val = str(raw_val)
                full_val = disp_val

            esc_disp = html.escape(disp_val)
            esc_full = html.escape(full_val)
            mono_style = ' font-family: ui-monospace, Menlo, Consolas, monospace;' if is_mono else ""
            should_wrap = col.get("wrap", False)
            wrap_style = 'white-space: normal; word-break: break-word;' if should_wrap else 'overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'

            tbody_parts.append(
                f'<td title="{esc_full}" style="text-align: {align}; padding: 7px 8px; '
                f'font-size: 11.5px; color: #172536; vertical-align: middle; '
                f'{wrap_style} font-variant-numeric: tabular-nums;{mono_style}">{esc_disp}</td>'
            )
        tbody_parts.append('</tr>')
    tbody_parts.append('</tbody>')
    tbody_html = "".join(tbody_parts)

    table_css = (
        'table-layout: fixed; width: 100%; border-collapse: collapse; '
        'border: 1px solid #DFE5EC; border-radius: 4px; overflow: hidden; '
        'margin: 4px 0 8px 0;'
    )

    return f'<table{tbl_id_attr} style="{table_css}">{colgroup_html}{thead_html}{tbody_html}</table>'
