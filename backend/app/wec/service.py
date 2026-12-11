"""
Temveris – Work Evidence Chain (WEC) Service
=============================================
Handles:
  * Hash-chained immutable audit records (WorkEvidenceChain)
  * Versioned, idempotent event emission (WorkEvent)
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session

from database import models


# ──────────────────────────────────────────────
# HASH CHAIN HELPERS
# ──────────────────────────────────────────────

def _compute_hash(
    record_id: str,
    user_id: int,
    timestamp: str,
    action_type: str,
    previous_hash: str,
    payload: dict,
) -> str:
    """SHA-256 hash over the core WEC fields to form a tamper-evident chain."""
    raw = ":".join([
        record_id,
        str(user_id),
        timestamp,
        action_type,
        previous_hash or "",
        json.dumps(payload or {}, sort_keys=True, separators=(",", ":")),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _get_previous_hash(db: Session, user_id: int) -> Optional[str]:
    """Return the current_hash of the most recent WEC entry for this user."""
    last = (
        db.query(models.WorkEvidenceChain)
        .filter(models.WorkEvidenceChain.user_id == user_id)
        .order_by(models.WorkEvidenceChain.id.desc())
        .first()
    )
    return last.current_hash if last else None


# ──────────────────────────────────────────────
# WEC ENTRY CREATION
# ──────────────────────────────────────────────

def create_wec_entry(
    db: Session,
    user_id: int,
    action_type: str,
    session_id: Optional[int] = None,
    device_info: Optional[Dict[str, Any]] = None,
    payload: Optional[Dict[str, Any]] = None,
    organization_id: Optional[int] = None,
) -> models.WorkEvidenceChain:
    """
    Create one append-only, hash-chained Work Evidence Chain record.
    The caller is responsible for calling db.commit() after this.
    """
    record_id    = str(uuid.uuid4())
    now          = datetime.now(timezone.utc)
    prev_hash    = _get_previous_hash(db, user_id)
    current_hash = _compute_hash(
        record_id, user_id, now.isoformat(), action_type, prev_hash or "", payload or {}
    )

    entry = models.WorkEvidenceChain(
        work_record_id    = record_id,
        user_id           = user_id,
        organization_id   = organization_id,
        session_id        = session_id,
        timestamp         = now,
        action_type       = action_type,
        device_info       = device_info or {},
        previous_hash     = prev_hash,
        current_hash      = current_hash,
        validation_status = "valid",
        integrity_score   = 1.0,
        payload           = payload or {},
    )
    db.add(entry)
    return entry


# ──────────────────────────────────────────────
# EVENT EMISSION
# ──────────────────────────────────────────────

def emit_work_event(
    db: Session,
    event_type: str,
    user_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    session_id: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
    idempotency_key: Optional[str] = None,
    wec_id: Optional[str] = None,
) -> models.WorkEvent:
    """
    Emit a versioned work event.
    If idempotency_key is provided and already exists, returns the existing event (no duplicate).
    The caller is responsible for calling db.commit() after this.
    """
    if idempotency_key:
        existing = (
            db.query(models.WorkEvent)
            .filter(models.WorkEvent.idempotency_key == idempotency_key)
            .first()
        )
        if existing:
            return existing

    event = models.WorkEvent(
        event_id        = str(uuid.uuid4()),
        event_type      = event_type,
        event_version   = "1.0",
        user_id         = user_id,
        organization_id = organization_id,
        session_id      = session_id,
        payload         = payload or {},
        idempotency_key = idempotency_key,
        processed       = True,
        wec_id          = wec_id,
    )
    db.add(event)
    return event


# ──────────────────────────────────────────────
# CHAIN VERIFICATION
# ──────────────────────────────────────────────

def verify_chain(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Walk the entire WEC for a user and verify every hash link is intact.
    Returns a summary of chain integrity.
    """
    entries = (
        db.query(models.WorkEvidenceChain)
        .filter(models.WorkEvidenceChain.user_id == user_id)
        .order_by(models.WorkEvidenceChain.id.asc())
        .all()
    )

    if not entries:
        return {"valid": True, "total": 0, "broken_links": []}

    broken: List[Dict[str, Any]] = []
    prev_hash: Optional[str] = None

    for entry in entries:
        expected = _compute_hash(
            entry.work_record_id,
            entry.user_id,
            entry.timestamp.isoformat(),
            entry.action_type,
            entry.previous_hash or "",
            entry.payload or {},
        )
        # Verify stored hash matches recomputed hash
        if entry.current_hash != expected:
            broken.append({
                "work_record_id": entry.work_record_id,
                "reason": "hash_mismatch",
                "stored":   entry.current_hash,
                "expected": expected,
            })
        # Verify chain link (previous_hash pointer)
        if prev_hash is not None and entry.previous_hash != prev_hash:
            broken.append({
                "work_record_id": entry.work_record_id,
                "reason": "broken_chain_link",
                "expected_prev": prev_hash,
                "stored_prev":   entry.previous_hash,
            })
        prev_hash = entry.current_hash

    return {
        "valid":        len(broken) == 0,
        "total":        len(entries),
        "broken_links": broken,
    }
