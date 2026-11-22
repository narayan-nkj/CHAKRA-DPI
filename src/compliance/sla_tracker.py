"""Statutory 60-Day SLA Tracker under RBI Draft KYC Directions 2026 (Annex III).

Tracks the 60-day statutory timeline for customer protection:
1. t0: Advisory / Lien log creation timestamp.
2. d20: Customer explanation & evidence submission window (t0 + 20 days default).
3. d30: Bank internal determination and review cap (t0 + 30 days default).
4. d60: Law Enforcement Agency (LEA) statutory resolution ceiling (t0 + 60 days default).

All clock initializations and state transitions are cryptographically logged to the
tamper-evident compliance ledger (grievance_disagreement_log) via AuditLedger.
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Union

from src.compliance.audit_ledger import AuditLedger

# Statutory Status Identifiers
STATUS_WITHIN_CUSTOMER_WINDOW = "WITHIN_CUSTOMER_WINDOW"
STATUS_WITHIN_BANK_WINDOW = "WITHIN_BANK_WINDOW"
STATUS_WITHIN_LEA_WINDOW = "WITHIN_LEA_WINDOW"
STATUS_RESOLVED_NO_ACTION = "RESOLVED_NO_ACTION"
STATUS_RESOLVED_CONFIRMED = "RESOLVED_CONFIRMED"
STATUS_EXPIRED_UNRESOLVED = "EXPIRED_UNRESOLVED"

VALID_STATUSES = {
    STATUS_WITHIN_CUSTOMER_WINDOW,
    STATUS_WITHIN_BANK_WINDOW,
    STATUS_WITHIN_LEA_WINDOW,
    STATUS_RESOLVED_NO_ACTION,
    STATUS_RESOLVED_CONFIRMED,
    STATUS_EXPIRED_UNRESOLVED,
}


def parse_iso_datetime(dt_val: Union[str, datetime]) -> datetime:
    """Parse ISO datetime string into UTC datetime object."""
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            return dt_val.replace(tzinfo=timezone.utc)
        return dt_val.astimezone(timezone.utc)
    # Parse string
    cleaned = dt_val.replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SLATracker:
    """Manages statutory countdowns and audit trails under RBI 2026 directions."""

    def __init__(
        self,
        db_path: str = "data/audit/compliance_ledger.db",
        ledger: Optional[AuditLedger] = None,
        customer_days: int = 20,
        bank_days: int = 30,
        lea_days: int = 60,
    ) -> None:
        self.db_path = db_path
        self.ledger = ledger or AuditLedger(db_path=db_path)
        self.customer_days = int(customer_days)
        self.bank_days = int(bank_days)
        self.lea_days = int(lea_days)

        if not (self.customer_days < self.bank_days < self.lea_days):
            raise ValueError(
                f"SLA days must be strictly increasing: {self.customer_days} < {self.bank_days} < {self.lea_days}"
            )

        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        """Create database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def create_sla_clock(
        self,
        case_id: str,
        t0_ts: Optional[Union[datetime, str]] = None,
        clock_id: Optional[str] = None,
        extension_note: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Initialize an SLA clock for an advisory case."""
        cid = clock_id or f"CLK-{uuid.uuid4().hex[:16].upper()}"

        if t0_ts is None:
            t0_dt = datetime.now(timezone.utc)
        else:
            t0_dt = parse_iso_datetime(t0_ts)

        t0_iso = t0_dt.isoformat()
        d20_iso = (t0_dt + timedelta(days=self.customer_days)).isoformat()
        d30_iso = (t0_dt + timedelta(days=self.bank_days)).isoformat()
        d60_iso = (t0_dt + timedelta(days=self.lea_days)).isoformat()

        initial_status = STATUS_WITHIN_CUSTOMER_WINDOW

        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO sla_clock_events
            (clock_id, case_id, t0_advisory_ts, d20_explanation_due, d30_bank_decision_due, d60_lea_hard_cap, current_status, extension_note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                cid,
                case_id,
                t0_iso,
                d20_iso,
                d30_iso,
                d60_iso,
                initial_status,
                extension_note,
            ),
        )
        conn.commit()
        conn.close()

        # Log transition into cryptographic audit ledger
        self.ledger.append_sla_transition(
            case_id=case_id,
            new_status=initial_status,
            actor="OFFICER",
            reason=f"SLA clock created. d20={d20_iso[:10]}, d30={d30_iso[:10]}, d60={d60_iso[:10]}",
            escalation_ref=cid,
            logged_at=t0_iso,
        )

        return {
            "clock_id": cid,
            "case_id": case_id,
            "t0_advisory_ts": t0_iso,
            "d20_explanation_due": d20_iso,
            "d30_bank_decision_due": d30_iso,
            "d60_lea_hard_cap": d60_iso,
            "current_status": initial_status,
            "extension_note": extension_note,
        }

    def get_clock(self, case_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve SLA clock row for case_id."""
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM sla_clock_events WHERE case_id=? ORDER BY ROWID DESC LIMIT 1;",
            (case_id,),
        )
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    def get_clock_status(
        self,
        case_id: str,
        as_of_ts: Optional[Union[datetime, str]] = None,
    ) -> Dict[str, Any]:
        """Compute the dynamic statutory status and remaining days for a case."""
        clock = self.get_clock(case_id)
        if not clock:
            raise KeyError(f"No SLA clock found for case_id '{case_id}'")

        if as_of_ts is None:
            now_dt = datetime.now(timezone.utc)
        else:
            now_dt = parse_iso_datetime(as_of_ts)

        t0_dt = parse_iso_datetime(clock["t0_advisory_ts"])
        d20_dt = parse_iso_datetime(clock["d20_explanation_due"])
        d30_dt = parse_iso_datetime(clock["d30_bank_decision_due"])
        d60_dt = parse_iso_datetime(clock["d60_lea_hard_cap"])

        # Compute elapsed and remaining days
        days_elapsed = max(0.0, (now_dt - t0_dt).total_seconds() / 86400.0)
        days_to_d20 = (d20_dt - now_dt).total_seconds() / 86400.0
        days_to_d30 = (d30_dt - now_dt).total_seconds() / 86400.0
        days_to_d60 = (d60_dt - now_dt).total_seconds() / 86400.0

        current_stored = str(clock["current_status"])

        # Compute dynamic status if not already terminal
        if current_stored in (STATUS_RESOLVED_NO_ACTION, STATUS_RESOLVED_CONFIRMED):
            computed_stage = current_stored
            is_expired = False
        elif now_dt >= d60_dt:
            computed_stage = STATUS_EXPIRED_UNRESOLVED
            is_expired = True
        elif now_dt >= d30_dt:
            computed_stage = STATUS_WITHIN_LEA_WINDOW
            is_expired = False
        elif now_dt >= d20_dt:
            computed_stage = STATUS_WITHIN_BANK_WINDOW
            is_expired = False
        else:
            computed_stage = STATUS_WITHIN_CUSTOMER_WINDOW
            is_expired = False

        return {
            "clock_id": clock["clock_id"],
            "case_id": case_id,
            "t0_advisory_ts": clock["t0_advisory_ts"],
            "d20_explanation_due": clock["d20_explanation_due"],
            "d30_bank_decision_due": clock["d30_bank_decision_due"],
            "d60_lea_hard_cap": clock["d60_lea_hard_cap"],
            "stored_status": current_stored,
            "computed_stage": computed_stage,
            "days_elapsed": round(days_elapsed, 2),
            "days_to_d20": round(days_to_d20, 2),
            "days_to_d30": round(days_to_d30, 2),
            "days_to_d60": round(days_to_d60, 2),
            "is_expired": is_expired,
            "extension_note": clock["extension_note"],
        }

    def record_transition(
        self,
        case_id: str,
        new_status: str,
        actor: str = "OFFICER",
        reason: str = "",
        extension_note: Optional[str] = None,
        timestamp: Optional[Union[datetime, str]] = None,
    ) -> Dict[str, Any]:
        """Record a statutory status change in SQLite and the audit ledger."""
        if new_status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{new_status}'. Must be one of {sorted(VALID_STATUSES)}")

        clock = self.get_clock(case_id)
        if not clock:
            raise KeyError(f"No SLA clock found for case_id '{case_id}'")

        log_ts = (
            datetime.now(timezone.utc).isoformat()
            if timestamp is None
            else parse_iso_datetime(timestamp).isoformat()
        )

        note_to_save = extension_note or clock["extension_note"]

        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE sla_clock_events
            SET current_status = ?, extension_note = ?
            WHERE clock_id = ?;
            """,
            (new_status, note_to_save, clock["clock_id"]),
        )
        conn.commit()
        conn.close()

        # Cryptographically append to audit ledger
        self.ledger.append_sla_transition(
            case_id=case_id,
            new_status=new_status,
            actor=actor,
            reason=reason,
            escalation_ref=clock["clock_id"],
            logged_at=log_ts,
        )

        return {
            "clock_id": clock["clock_id"],
            "case_id": case_id,
            "previous_status": clock["current_status"],
            "new_status": new_status,
            "updated_at": log_ts,
            "reason": reason,
            "extension_note": note_to_save,
        }

    def list_clocks(self) -> List[Dict[str, Any]]:
        """List all SLA clocks in the database."""
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM sla_clock_events ORDER BY ROWID ASC;")
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def list_expired_clocks(
        self, as_of_ts: Optional[Union[datetime, str]] = None
    ) -> List[Dict[str, Any]]:
        """Return all clocks where 60-day hard statutory cap has elapsed without resolution."""
        all_clocks = self.list_clocks()
        expired: List[Dict[str, Any]] = []
        for c in all_clocks:
            status = self.get_clock_status(c["case_id"], as_of_ts=as_of_ts)
            if status["is_expired"] and status["stored_status"] not in (
                STATUS_RESOLVED_NO_ACTION,
                STATUS_RESOLVED_CONFIRMED,
            ):
                expired.append(status)
        return expired
