# Tamper-Evident Cryptographic Audit Ledger

**Specification Document:** Guide Day 18 / PRD Section 4.4 & Section 8  
**System Module:** `src/compliance/audit_ledger.py`  
**Database Path:** `data/audit/compliance_ledger.db`  
**Security Classification:** High-Integrity Append-Only Compliance Record  

---

## 1. Architectural Intent: Tamper-Evident vs. Tamper-Proof

A foundational design principle of the CHAKRA-DPI compliance layer is honesty about security boundaries:

> [!IMPORTANT]
> **Tamper-EVIDENT, Not Tamper-PROOF:**  
> In any computer system where an operating system administrator or host infrastructure operator possesses raw disk write privileges, no local software system or database engine can claim to be physically "tamper-proof." An administrator with root or physical storage access could delete the entire database file, drop tables, or reinitialize storage.  
> 
> However, CHAKRA-DPI guarantees that the audit trail is **strictly tamper-EVIDENT**:
> 1. Any post-hoc modification to a historical decision, reason string, or timestamp invalidates the SHA-256 hash of that record.
> 2. Any retroactive insertion or row reordering breaks the previous-hash pointer (`prev_hash`) of subsequent records.
> 3. Any omission or deletion of an intermediate record causes an immediate mathematical break in the hash chain.
> 4. Verification tooling (`AuditLedger.verify_chain()`) detects any inconsistency deterministically and pinpoints the exact corrupted row index.

---

## 2. Cryptographic Hash-Chaining Formulation

Every record appended to the compliance audit tables (`reviewer_decisions` and `grievance_disagreement_log`) participates in a linear SHA-256 cryptographic hash chain analogous to a blockchain header chain:

$$\text{row\_hash}_i = \text{SHA256}(\text{prev\_hash}_i \parallel \text{canonical\_json}(\text{payload}_i))$$

### 2.1 The Genesis Block Pointer
For the initial row in each audited table ($i = 0$), there is no prior transaction. A fixed, documented 64-character hexadecimal constant is established as the canonical genesis anchor:

$$\text{GENESIS\_HASH} = \underbrace{\text{"0000000000000000000000000000000000000000000000000000000000000000"}}_{\text{64 hexadecimal zeros}}$$

### 2.2 Canonical JSON Specification
To prevent formatting discrepancies (such as whitespace differences, newline conventions, or dictionary key iteration randomness across programming environments) from altering cryptographic digests, all payloads undergo strict canonicalization prior to hashing:

1. **Strict Key Sorting:** Dictionary keys are sorted in ascending lexicographical ASCII order (`sort_keys=True`).
2. **Compact Separators:** No whitespace is permitted around punctuation separators (`separators=(',', ':')`).
3. **UTF-8 Character Preservation:** Characters are encoded directly as UTF-8 without escaping (`ensure_ascii=False`), ensuring consistent representation for Indian vernacular scripts (e.g., Bengali, Hindi) and unicode text.

```python
def canonical_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
```

### 2.3 Payload Content Fields
Only the semantic business content fields are serialized into the hash payload; primary keys and hash pointers themselves are excluded from `payload_json` to prevent circular dependencies:

* **For `reviewer_decisions`:**
  ```json
  {
    "case_id": "SYN-0042",
    "decided_at": "2026-11-22T10:30:00Z",
    "decision_type": "REFER_BANK_LEA",
    "officer_reasoning": "High pass-through velocity (V_p=0.94) within 5-hop mule chain.",
    "reviewer_id": "NO_KOLKATA_01"
  }
  ```
* **For `grievance_disagreement_log`:**
  ```json
  {
    "actor": "CUSTOMER",
    "case_id": "SYN-0042",
    "escalation_ref": "ESC-2026-0891",
    "logged_at": "2026-11-22T12:00:00Z",
    "statement_text": "Account used exclusively for genuine festival logistics; no mule involvement."
  }
  ```

---

## 3. Database-Level Immutability (SQLite Triggers)

Application-level checks are reinforced by database engine constraints. Four SQLite triggers created in `src/init_dbs.py` prevent mutation or deletion even if an unauthorized query bypasses the Python service layer:

```sql
-- Prevent updates to reviewer decisions
CREATE TRIGGER IF NOT EXISTS abort_reviewer_decisions_update
BEFORE UPDATE ON reviewer_decisions
BEGIN
    SELECT RAISE(ABORT, 'Audit ledger is append-only: UPDATE prohibited on reviewer_decisions');
END;

-- Prevent deletes from reviewer decisions
CREATE TRIGGER IF NOT EXISTS abort_reviewer_decisions_delete
BEFORE DELETE ON reviewer_decisions
BEGIN
    SELECT RAISE(ABORT, 'Audit ledger is append-only: DELETE prohibited on reviewer_decisions');
END;

-- Prevent updates to grievance disagreement log
CREATE TRIGGER IF NOT EXISTS abort_grievance_log_update
BEFORE UPDATE ON grievance_disagreement_log
BEGIN
    SELECT RAISE(ABORT, 'Audit ledger is append-only: UPDATE prohibited on grievance_disagreement_log');
END;

-- Prevent deletes from grievance disagreement log
CREATE TRIGGER IF NOT EXISTS abort_grievance_log_delete
BEFORE DELETE ON grievance_disagreement_log
BEGIN
    SELECT RAISE(ABORT, 'Audit ledger is append-only: DELETE prohibited on grievance_disagreement_log');
END;
```

---

## 4. Verification Workflow for Auditors and Regulators

The `AuditLedger.verify_chain(table_name)` method performs a full chronological verification of the audit trail:

```mermaid
flowchart TD
    Start["Start Verification (ROWID ASC)"] --> Gen["Set expected_prev = GENESIS_HASH"]
    Gen --> RowCheck{"More Rows?"}
    RowCheck -- Yes --> CheckLink{"row.prev_hash == expected_prev?"}
    CheckLink -- No --> Break["Flag Chain Linkage Error"]
    CheckLink -- Yes --> Recompute["Reconstruct Canonical Payload & Hash"]
    Recompute --> CheckHash{"computed_hash == row.row_hash?"}
    CheckHash -- No --> Mismatch["Flag Payload Tamper Error"]
    CheckHash -- Yes --> Advance["expected_prev = row.row_hash"]
    Advance --> RowCheck
    Break --> RecordErr["Append to Error Log"]
    Mismatch --> RecordErr
    RecordErr --> RowCheck
    RowCheck -- No --> Eval{"Errors == 0?"}
    Eval -- Yes --> Pass["Result: CHAIN INTEGRITY VALID"]
    Eval -- No --> Fail["Result: CHAIN CORRUPTED (Report Offending Rows)"]
```

Auditors, Ombudsman committees, or appellate judicial bodies can run:
```bash
python -c "from src.compliance.audit_ledger import AuditLedger; ledger = AuditLedger(); print(ledger.verify_chain('reviewer_decisions'))"
```

---

## 5. Non-PII Compliance & Privacy Isolation

The audit ledger strictly complies with the CHAKRA-DPI Zero-PII boundary:
* No bank account numbers (`ACC_BANK_*`), citizen names, Aadhaar numbers, PAN, or phone numbers are recorded in `compliance_ledger.db`.
* Decisions and grievances reference only `case_id` (e.g., `SYN-0042`) or `token` strings, maintaining physical separation from bank-local vaults (`data/banks/bank_{x}.db`).
