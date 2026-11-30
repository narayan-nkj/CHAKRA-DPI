"""Deterministic vernacular customer notice and statutory advisory generator.

Implements Guide Day 16 / PRD Section 2.1 (FR-5), Section 3 Layer 4 & Section 8:
1. Multi-Lingual Statutory Advisories (EN, BN, HI):
   - Generates templated notices for citizens in English, Bengali, and Hindi.
   - Prominently displays legal review warnings on Bengali and Hindi translations
     indicating they are research drafts requiring certified legal and native-speaker review.
2. Surgical Proportional Lien Math:
   - Clearly computes and displays:
     Total Account Balance: ₹85,000
     Disputed Transaction Lien: ₹2,500
     Unrestricted Livelihood Balance: ₹82,500
   - Protects innocent citizens from catastrophic blanket account freezes.
3. Integrated RBI Statutory Deadlines (from Step 2 SLATracker):
   - Day 20 customer explanation due date (d20).
   - Day 30 bank internal review due date (d30).
   - Day 60 statutory LEA resolution hard ceiling (d60).
4. Explainer Reason Code Ingestion:
   - Ingests reason codes from src.risk_service.explainer.
5. Regulatory Export Formats:
   - FIU-IND Suspicious Transaction Report (STR) JSON format.
   - National Cybercrime Reporting Portal (NCRP) JSON format.
   - Watermarked with "SYNTHETIC - NOT FOR FILING" on all regulatory outputs.
6. Audit Ledger Logging:
   - Persists each notice into customer_notices and logs the issuance event
     into the cryptographic hash-chained audit ledger.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from src.compliance.audit_ledger import AuditLedger
from src.compliance.sla_tracker import SLATracker, parse_iso_datetime

LEGAL_REVIEW_NOTICE_BN = (
    "[সতর্কীকরণ: এই বাংলা বয়ানটি গবেষণামূলক খসড়া; ব্যাংকিং ব্যবহারের পূর্বে "
    "সার্টিফাইড আইনি ও স্থানীয় মাতৃভাষী বিশেষজ্ঞ দ্বারা পর্যালোচিত হওয়া আবশ্যক।]\n"
    "[LEGAL NOTICE: Synthetic Bengali research draft requiring certified legal and native-speaker review.]"
)

LEGAL_REVIEW_NOTICE_HI = (
    "[चेतावनी: यह हिंदी मसौदा अनुसंधान प्रयोजनों हेतु है; बैंकिंग उपयोग से पूर्व "
    "प्रमाणित कानूनी और मूल-भाषाई विशेषज्ञों द्वारा समीक्षा अनिवार्य है।]\n"
    "[LEGAL NOTICE: Synthetic Hindi research draft requiring certified legal and native-speaker review.]"
)

SYNTHETIC_REGULATORY_MARKER = "SYNTHETIC - NOT FOR FILING"


class NoticeEngine:
    """Deterministic vernacular notice and regulatory reporting engine."""

    def __init__(
        self,
        templates_dir: str = "configs/notice_templates",
        db_path: str = "data/audit/compliance_ledger.db",
        ledger: Optional[AuditLedger] = None,
        sla_tracker: Optional[SLATracker] = None,
    ) -> None:
        self.templates_dir = templates_dir
        self.db_path = db_path
        self.ledger = ledger or AuditLedger(db_path=db_path)
        self.sla_tracker = sla_tracker or SLATracker(db_path=db_path, ledger=self.ledger)
        self.templates = self._load_templates()

    def _load_templates(self) -> Dict[str, Dict[str, Any]]:
        """Load localized template JSON files (en, bn, hi)."""
        templates: Dict[str, Dict[str, Any]] = {}
        for lang in ("EN", "BN", "HI"):
            file_path = os.path.join(self.templates_dir, f"{lang.lower()}.json")
            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as f:
                    templates[lang] = json.load(f)
            else:
                raise FileNotFoundError(f"Missing required notice template: {file_path}")
        return templates

    def _get_connection(self) -> sqlite3.Connection:
        """Create database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def format_lien_math(
        self, total_balance_inr: float, disputed_lien_inr: float
    ) -> Dict[str, float]:
        """Compute surgical proportional lien arithmetic ensuring non-negative balances."""
        tot = max(0.0, float(total_balance_inr))
        disputed = max(0.0, float(disputed_lien_inr))
        lien_applied = min(tot, disputed)
        unrestricted = max(0.0, tot - lien_applied)
        return {
            "total_balance_inr": round(tot, 2),
            "disputed_lien_inr": round(lien_applied, 2),
            "unrestricted_balance_inr": round(unrestricted, 2),
        }

    def generate_customer_notice(
        self,
        case_id: str,
        language: str,
        total_balance_inr: float,
        disputed_lien_inr: float,
        explainer_payload: Optional[Dict[str, Any]] = None,
        sla_dates: Optional[Dict[str, str]] = None,
        notice_id: Optional[str] = None,
        generated_at: Optional[Union[datetime, str]] = None,
    ) -> Dict[str, Any]:
        """Generate a deterministic vernacular customer advisory notice."""
        lang_upper = language.upper()
        if lang_upper not in ("EN", "BN", "HI"):
            raise ValueError(f"Unsupported language '{language}'. Must be 'EN', 'BN', or 'HI'")

        template = self.templates[lang_upper]
        nid = notice_id or f"NOTIF-{lang_upper}-{uuid.uuid4().hex[:12].upper()}"

        gen_ts = (
            datetime.now(timezone.utc).isoformat()
            if generated_at is None
            else parse_iso_datetime(generated_at).isoformat()
        )

        # 1. Proportional Lien Math
        lien_math = self.format_lien_math(total_balance_inr, disputed_lien_inr)

        # 2. SLA Deadlines
        if not sla_dates:
            clock = self.sla_tracker.get_clock(case_id)
            if not clock:
                # Auto-initialize clock if not already present
                clock = self.sla_tracker.create_sla_clock(case_id=case_id, t0_ts=gen_ts)
            sla_dates = {
                "t0_advisory_ts": clock["t0_advisory_ts"],
                "d20_explanation_due": clock["d20_explanation_due"],
                "d30_bank_decision_due": clock["d30_bank_decision_due"],
                "d60_lea_hard_cap": clock["d60_lea_hard_cap"],
            }

        # 3. Reason Codes
        reason_codes: List[Dict[str, Any]] = []
        if explainer_payload and "reason_codes" in explainer_payload:
            reason_codes = explainer_payload["reason_codes"]
        elif explainer_payload and isinstance(explainer_payload.get("reasons"), list):
            reason_codes = explainer_payload["reasons"]

        # Build reason explanations in current language
        reason_descriptions = template.get("reason_code_descriptions", {})
        translated_reasons: List[str] = []
        for rc in reason_codes:
            code = rc.get("code") if isinstance(rc, dict) else str(rc)
            desc = reason_descriptions.get(
                code,
                rc.get("description", code) if isinstance(rc, dict) else code,
            )
            translated_reasons.append(f"• [{code}] {desc}")

        if not translated_reasons:
            fallback = reason_descriptions.get("RC_BASELINE_NORMAL", "Standard account monitoring.")
            translated_reasons.append(f"• [RC_BASELINE_NORMAL] {fallback}")

        reasons_block = "\n".join(translated_reasons)

        # 4. Construct Full Notice Body
        legal_warning_header = ""
        if lang_upper == "BN":
            legal_warning_header = f"{LEGAL_REVIEW_NOTICE_BN}\n\n"
        elif lang_upper == "HI":
            legal_warning_header = f"{LEGAL_REVIEW_NOTICE_HI}\n\n"

        d20_str = sla_dates["d20_explanation_due"][:10]
        d30_str = sla_dates["d30_bank_decision_due"][:10]
        d60_str = sla_dates["d60_lea_hard_cap"][:10]

        notice_body = (
            f"{legal_warning_header}"
            f"================================================================================\n"
            f"{template['title']}\n"
            f"================================================================================\n"
            f"Notice ID: {nid}  |  Case Reference: {case_id}  |  Date: {gen_ts[:10]}\n"
            f"Statutory Authority: {template.get('statutory_authority', 'RBI 2026')}\n"
            f"--------------------------------------------------------------------------------\n\n"
            f"{template['salutation']}\n\n"
            f"{template['proportional_lien_explanation']}\n\n"
            f"ACCOUNT BALANCE & PROPORTIONAL LIEN BREAKDOWN:\n"
            f"  1. Total Account Balance:          INR {lien_math['total_balance_inr']:,.2f}\n"
            f"  2. Disputed Inflow (Provisional):  INR {lien_math['disputed_lien_inr']:,.2f}  [LIEN APPLIED]\n"
            f"  3. Unrestricted Livelihood Fund:   INR {lien_math['unrestricted_balance_inr']:,.2f}  [FREELY ACCESSIBLE]\n\n"
            f"TECHNICAL REASON CODES & ADVISORY BASIS:\n"
            f"{reasons_block}\n\n"
            f"STATUTORY 60-DAY TIMELINE (reference - needs legal review: RBI Annex III):\n"
            f"  • Day 20 Customer Explanation Due:  {d20_str}\n"
            f"  • Day 30 Bank Decision Deadline:    {d30_str}\n"
            f"  • Day 60 Law Enforcement Hard Cap:  {d60_str}\n\n"
            f"YOUR RIGHTS & NEXT STEPS:\n"
            f"{template['dispute_rights']}\n\n"
            f"{template['appeal_instructions']}\n\n"
            f"Disclaimer: {template['review_disclaimer']}\n"
            f"================================================================================"
        )

        reason_codes_json = json.dumps(reason_codes, ensure_ascii=False)

        # 5. Persist to customer_notices table
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO customer_notices
            (notice_id, case_id, language, template_version, reason_codes_json, notice_body, generated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                nid,
                case_id,
                lang_upper,
                template["template_version"],
                reason_codes_json,
                notice_body,
                gen_ts,
            ),
        )
        conn.commit()
        conn.close()

        # 6. Log issuance event to audit ledger
        body_sha256 = hashlib.sha256(notice_body.encode("utf-8")).hexdigest()
        self.ledger.append_notice_log(
            case_id=case_id,
            notice_id=nid,
            language=lang_upper,
            template_version=template["template_version"],
            logged_at=gen_ts,
            notice_body_sha256=body_sha256,
        )

        return {
            "notice_id": nid,
            "case_id": case_id,
            "language": lang_upper,
            "template_version": template["template_version"],
            "total_balance_inr": lien_math["total_balance_inr"],
            "disputed_lien_inr": lien_math["disputed_lien_inr"],
            "unrestricted_balance_inr": lien_math["unrestricted_balance_inr"],
            "sla_dates": sla_dates,
            "reason_codes": reason_codes,
            "notice_body": notice_body,
            "legal_review_required": lang_upper in ("BN", "HI"),
            "generated_at": gen_ts,
        }

    def generate_fiu_str(
        self,
        case_id: str,
        target_token: str,
        score_p: float,
        score_band: str,
        disputed_amount_inr: float,
        reason_codes: List[Dict[str, Any]],
        sla_dates: Optional[Dict[str, str]] = None,
        source_bank_id: str = "BANK_C",
    ) -> Dict[str, Any]:
        """Generate synthetic FIU-IND Suspicious Transaction Report (STR) JSON format."""
        if not sla_dates:
            clock = self.sla_tracker.get_clock(case_id)
            if clock:
                sla_dates = {
                    "t0_advisory_ts": clock["t0_advisory_ts"],
                    "d20_explanation_due": clock["d20_explanation_due"],
                    "d30_bank_decision_due": clock["d30_bank_decision_due"],
                    "d60_lea_hard_cap": clock["d60_lea_hard_cap"],
                }
            else:
                sla_dates = {}

        return {
            "regulatory_marker": SYNTHETIC_REGULATORY_MARKER,
            "synthetic_data_indicator": True,
            "disclaimer": (
                "SYNTHETIC PROTOTYPE DATA - NOT FOR OFFICIAL FILING WITH FINANCIAL "
                "INTELLIGENCE UNIT (FIU-IND) OR ANY LAW ENFORCEMENT AGENCY."
            ),
            "report_metadata": {
                "report_type": "STR_CROSS_BANK_VELOCITY_ADVISORY",
                "reporting_entity": source_bank_id,
                "case_id": case_id,
                "fiu_synthetic_ref": f"FIU-SYN-{uuid.uuid4().hex[:12].upper()}",
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            "subject_intelligence": {
                "pseudonymous_token": target_token,
                "calibrated_risk_score": round(score_p, 4),
                "advisory_band": score_band,
                "disputed_inflow_inr": round(disputed_amount_inr, 2),
            },
            "suspicion_indicators": reason_codes,
            "statutory_sla_clock": sla_dates,
        }

    def generate_ncrp_json(
        self,
        case_id: str,
        target_token: str,
        disputed_lien_inr: float,
        unrestricted_balance_inr: float,
        complaint_category: str = "FINANCIAL_FRAUD_VELOCITY",
        sla_dates: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Generate synthetic NCRP incident record with lien and balance proportionality."""
        if not sla_dates:
            clock = self.sla_tracker.get_clock(case_id)
            if clock:
                sla_dates = {
                    "t0_advisory_ts": clock["t0_advisory_ts"],
                    "d20_explanation_due": clock["d20_explanation_due"],
                    "d30_bank_decision_due": clock["d30_bank_decision_due"],
                    "d60_lea_hard_cap": clock["d60_lea_hard_cap"],
                }
            else:
                sla_dates = {}

        return {
            "regulatory_marker": SYNTHETIC_REGULATORY_MARKER,
            "synthetic_data_indicator": True,
            "disclaimer": (
                "SYNTHETIC PROTOTYPE INCIDENT - NOT FOR OFFICIAL SUBMISSION TO THE "
                "NATIONAL CYBERCRIME REPORTING PORTAL (cybercrime.gov.in)."
            ),
            "ncrp_incident": {
                "case_id": case_id,
                "portal_ref": f"NCRP-SYN-{uuid.uuid4().hex[:12].upper()}",
                "incident_category": complaint_category,
                "target_pseudonymous_token": target_token,
                "proportional_action": {
                    "lien_applied_inr": round(disputed_lien_inr, 2),
                    "unrestricted_livelihood_balance_inr": round(unrestricted_balance_inr, 2),
                    "full_account_freeze_suppressed": True,
                },
                "statutory_deadlines": sla_dates,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        }

    def get_notices_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        """Retrieve all notices generated for case_id."""
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM customer_notices WHERE case_id=? ORDER BY ROWID ASC;",
            (case_id,),
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows
