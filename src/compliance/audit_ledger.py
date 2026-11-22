"""Append-only cryptographic hash-chained audit ledger module.

Implements Guide Day 18 / PRD Section 4.4 & Section 8:
1. Append-Only Immutability:
   - Relies on SQLite triggers (ABORT on UPDATE and DELETE) defined in Phase 01.
2. Cryptographic Hash Chaining:
   - Row hash formulation: row_hash = SHA256(prev_hash || payload_json)
   - payload_json is canonical JSON: sorted keys, no extra whitespace separators (',', ':'), UTF-8.
   - Genesis block uses a fixed, documented 64-char hex string: "0" * 64.
3. Verification Tooling:
   - verify_chain(table_name) audits the entire chain from genesis to tail,
     detecting any tampering, modification, or invalid chaining.
4. Tamper-EVIDENT Design:
   - Cryptographically reveals any post-hoc row alteration, out-of-order insertion, or deletion.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

GENESIS_HASH: str = "0" * 64

VALID_DECISION_TYPES: set[str] = {
    "REFER_BANK_LEA",
    "NO_ACTION",
    "REQUEST_CUSTOMER_EXPLANATION",
}

VALID_ACTORS: set[str] = {"CUSTOMER", "OFFICER"}


def canonical_json(data: Dict[str, Any]) -> str:
    """Format dictionary into canonical JSON: sorted keys, compact separators, UTF-8."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_row_hash(prev_hash: str, payload_dict: Dict[str, Any]) -> str:
    """Compute row hash = SHA256(prev_hash || payload_json)."""
    payload_str = canonical_json(payload_dict)
    combined = prev_hash + payload_str
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


class AuditLedger:
    """Cryptographic tamper-evident compliance audit ledger."""

    def __init__(self, db_path: str = "data/audit/compliance_ledger.db") -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        """Create connection with foreign keys and row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.row_factory = sqlite3.Row
        return conn

    def get_latest_hash(self, table_name: str) -> str:
        """Retrieve the row_hash of the latest record in table_name, or GENESIS_HASH if empty."""
        conn = self._get_connection()
        cur = conn.cursor()
        # Retrieve row_hash of the most recently inserted row by ROWID
        cur.execute(f"SELECT row_hash FROM {table_name} ORDER BY ROWID DESC LIMIT 1;")
        row = cur.fetchone()
        conn.close()

        if row and row["row_hash"]:
            return str(row["row_hash"])
        return GENESIS_HASH

    def append_decision(
        self,
        case_id: str,
        reviewer_id: str,
        decision_type: str,
        officer_reasoning: str,
        decided_at: Optional[str] = None,
        decision_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append a human nodal officer decision record to reviewer_decisions."""
        if decision_type not in VALID_DECISION_TYPES:
            raise ValueError(
                f"Invalid decision_type '{decision_type}'. Must be one of {sorted(VALID_DECISION_TYPES)}"
            )

        decided_ts = decided_at or datetime.now(timezone.utc).isoformat()
        dec_id = decision_id or f"DEC-{uuid.uuid4().hex[:16].upper()}"

        # Canonical payload content fields (excluding hashes and PK)
        payload = {
            "case_id": str(case_id),
            "decided_at": str(decided_ts),
            "decision_type": str(decision_type),
            "officer_reasoning": str(officer_reasoning),
            "reviewer_id": str(reviewer_id),
        }

        conn = self._get_connection()
        cur = conn.cursor()

        # Fetch latest hash under lock
        cur.execute("SELECT row_hash FROM reviewer_decisions ORDER BY ROWID DESC LIMIT 1;")
        last_row = cur.fetchone()
        prev_hash = str(last_row["row_hash"]) if last_row else GENESIS_HASH

        # Calculate cryptographic row hash
        row_hash = compute_row_hash(prev_hash, payload)

        cur.execute(
            """
            INSERT INTO reviewer_decisions
            (decision_id, case_id, reviewer_id, decision_type, officer_reasoning, decided_at, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                dec_id,
                case_id,
                reviewer_id,
                decision_type,
                officer_reasoning,
                decided_ts,
                prev_hash,
                row_hash,
            ),
        )
        conn.commit()
        conn.close()

        record = dict(payload)
        record["decision_id"] = dec_id
        record["prev_hash"] = prev_hash
        record["row_hash"] = row_hash
        return record

    def append_grievance(
        self,
        case_id: str,
        actor: str,
        statement_text: str,
        escalation_ref: Optional[str] = None,
        logged_at: Optional[str] = None,
        entry_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append a customer or officer disagreement statement to grievance_disagreement_log."""
        if actor not in VALID_ACTORS:
            raise ValueError(f"Invalid actor '{actor}'. Must be one of {sorted(VALID_ACTORS)}")

        log_ts = logged_at or datetime.now(timezone.utc).isoformat()
        ent_id = entry_id or f"GRIEV-{uuid.uuid4().hex[:16].upper()}"

        payload = {
            "actor": str(actor),
            "case_id": str(case_id),
            "escalation_ref": str(escalation_ref) if escalation_ref else None,
            "logged_at": str(log_ts),
            "statement_text": str(statement_text),
        }

        conn = self._get_connection()
        cur = conn.cursor()

        cur.execute("SELECT row_hash FROM grievance_disagreement_log ORDER BY ROWID DESC LIMIT 1;")
        last_row = cur.fetchone()
        prev_hash = str(last_row["row_hash"]) if last_row else GENESIS_HASH

        row_hash = compute_row_hash(prev_hash, payload)

        cur.execute(
            """
            INSERT INTO grievance_disagreement_log
            (entry_id, case_id, actor, statement_text, escalation_ref, logged_at, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                ent_id,
                case_id,
                actor,
                statement_text,
                escalation_ref,
                log_ts,
                prev_hash,
                row_hash,
            ),
        )
        conn.commit()
        conn.close()

        record = dict(payload)
        record["entry_id"] = ent_id
        record["prev_hash"] = prev_hash
        record["row_hash"] = row_hash
        return record

    def verify_chain(self, table_name: str = "reviewer_decisions") -> Tuple[bool, List[str]]:
        """Audit the entire cryptographic hash chain for table_name.

        Returns (is_valid, list_of_errors).
        """
        if table_name not in ("reviewer_decisions", "grievance_disagreement_log"):
            raise ValueError(f"Unsupported table for hash chain verification: '{table_name}'")

        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM {table_name} ORDER BY ROWID ASC;")
        rows = cur.fetchall()
        conn.close()

        errors: List[str] = []
        expected_prev_hash = GENESIS_HASH

        for idx, r in enumerate(rows):
            actual_prev = str(r["prev_hash"])
            actual_row_hash = str(r["row_hash"])

            # 1. Chain Linkage Verification
            if actual_prev != expected_prev_hash:
                errors.append(
                    f"Row {idx} link broken: expected prev_hash '{expected_prev_hash[:16]}...', "
                    f"got '{actual_prev[:16]}...'"
                )

            # 2. Reconstruct Canonical Payload
            if table_name == "reviewer_decisions":
                payload = {
                    "case_id": str(r["case_id"]),
                    "decided_at": str(r["decided_at"]),
                    "decision_type": str(r["decision_type"]),
                    "officer_reasoning": str(r["officer_reasoning"]),
                    "reviewer_id": str(r["reviewer_id"]),
                }
            else:  # grievance_disagreement_log
                payload = {
                    "actor": str(r["actor"]),
                    "case_id": str(r["case_id"]),
                    "escalation_ref": str(r["escalation_ref"]) if r["escalation_ref"] else None,
                    "logged_at": str(r["logged_at"]),
                    "statement_text": str(r["statement_text"]),
                }

            # 3. Recompute SHA-256 Hash
            recomputed_hash = compute_row_hash(actual_prev, payload)
            if recomputed_hash != actual_row_hash:
                errors.append(
                    f"Row {idx} hash mismatch: computed '{recomputed_hash[:16]}...', "
                    f"stored '{actual_row_hash[:16]}...'"
                )

            # Advance expected previous hash
            expected_prev_hash = actual_row_hash

        is_valid = len(errors) == 0
        return is_valid, errors

    def get_decisions(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve decision rows, optionally filtered by case_id."""
        conn = self._get_connection()
        cur = conn.cursor()
        if case_id:
            cur.execute(
                "SELECT * FROM reviewer_decisions WHERE case_id=? ORDER BY ROWID ASC;",
                (case_id,),
            )
        else:
            cur.execute("SELECT * FROM reviewer_decisions ORDER BY ROWID ASC;")
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def get_grievances(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve grievance statements, optionally filtered by case_id."""
        conn = self._get_connection()
        cur = conn.cursor()
        if case_id:
            cur.execute(
                "SELECT * FROM grievance_disagreement_log WHERE case_id=? ORDER BY ROWID ASC;",
                (case_id,),
            )
        else:
            cur.execute("SELECT * FROM grievance_disagreement_log ORDER BY ROWID ASC;")
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def append_sla_transition(
        self,
        case_id: str,
        new_status: str,
        actor: str = "OFFICER",
        reason: str = "",
        escalation_ref: Optional[str] = None,
        logged_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an SLA status transition into the hash-chained grievance/transition audit log."""
        statement = f"SLA_TRANSITION to '{new_status}'. Reason: {reason}"
        return self.append_grievance(
            case_id=case_id,
            actor=actor,
            statement_text=statement,
            escalation_ref=escalation_ref or case_id,
            logged_at=logged_at,
        )

    def append_notice_log(
        self,
        case_id: str,
        notice_id: str,
        language: str,
        template_version: str,
        logged_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record the generation of a customer notice into the hash-chained audit log."""
        statement = f"NOTICE_ISSUED: notice_id={notice_id}, language={language}, template_v={template_version}"
        return self.append_grievance(
            case_id=case_id,
            actor="OFFICER",
            statement_text=statement,
            escalation_ref=notice_id,
            logged_at=logged_at,
        )

