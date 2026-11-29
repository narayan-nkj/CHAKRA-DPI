"""Canonical Shared Lien Math Helper for CHAKRA-DPI UI.

Enforces uniform arithmetic across all views, calculators, notices, and docs:
Total: ₹87,500.00 = Unrestricted: ₹85,000.00 (97.14%) + Disputed: ₹2,500.00 (2.86%).
Display only — Never executes automated account freezes or liens.
"""

from __future__ import annotations
from typing import Any, Dict, Optional


def compute_canonical_lien_math(
    total_balance: float = 87500.0,
    disputed_amount: float = 2500.0,
    proposed_restriction: Optional[float] = None,
) -> Dict[str, Any]:
    """Compute canonical proportional lien arithmetic with exact rounding rules.

    Args:
        total_balance: Total ledger balance in INR (canonical demo default: 87,500.0).
        disputed_amount: Disputed transaction quantum in INR (canonical demo default: 2,500.0).
        proposed_restriction: Optional proposed lien amount (defaults to disputed_amount).

    Returns:
        Dict containing total_balance_inr, disputed_lien_inr, unrestricted_balance_inr,
        pct_preserved, pct_affected, and formatted display strings.
    """
    tot = max(0.0, float(total_balance))
    disp = max(0.0, float(disputed_amount))
    proposed = max(0.0, float(proposed_restriction if proposed_restriction is not None else disp))

    lien_applied = min(tot, disp)
    unrestricted = max(0.0, tot - lien_applied)

    if tot > 0.0:
        pct_affected = round((lien_applied / tot) * 100.0, 2)
        pct_preserved = round(100.0 - pct_affected, 2)
    else:
        pct_affected = 100.0
        pct_preserved = 0.0

    return {
        "total_balance_inr": tot,
        "disputed_lien_inr": lien_applied,
        "unrestricted_balance_inr": unrestricted,
        "proposed_restriction_inr": proposed,
        "pct_affected": pct_affected,      # 2.86% for standard (87500, 2500)
        "pct_preserved": pct_preserved,    # 97.14% for standard (87500, 2500)
        "display_total": f"₹{tot:,.2f}",
        "display_disputed": f"₹{lien_applied:,.2f}",
        "display_unrestricted": f"₹{unrestricted:,.2f}",
        "display_pct_preserved": f"{pct_preserved:.2f}%",
        "display_pct_affected": f"{pct_affected:.2f}%",
        "total_balance": tot,
        "disputed_lien": lien_applied,
        "unrestricted_balance": unrestricted,
    }
