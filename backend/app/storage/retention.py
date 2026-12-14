"""
Data-retention policy — per organization.
=========================================
How long a tenant's screenshots and activity captures are kept is a compliance
decision that belongs to the tenant, not to the deployment. It used to be a
single ``RETENTION_DAYS`` environment variable read once in ``main.py`` and
applied to every organization's data in one nightly sweep, so a customer with a
30-day statutory limit and a customer with a 12-month audit requirement could
not both be served by the same instance.

``retention.screenshot_days`` is org-scoped through the normal cascade. The
system default (30) is the previous global default, so nothing changes for an
existing tenant until they configure it.

Note the offboarding module already models retention correctly per jurisdiction
(``app/offboarding/constants.py::RETENTION_DAYS_DEFAULTS``); this covers the
operational tracking data that sweep does not own.
"""
from __future__ import annotations

import os
from typing import Dict, Optional

from sqlalchemy.orm import Session

SETTING_SCREENSHOT_RETENTION_DAYS = "retention.screenshot_days"

# The old global default. Still honoured as the SYSTEM default so an existing
# deployment that sets RETENTION_DAYS keeps its behaviour until tenants
# configure their own.
_ENV_DEFAULT = os.getenv("RETENTION_DAYS", "30")

SETTING_DEFAULTS: Dict[str, str] = {
    SETTING_SCREENSHOT_RETENTION_DAYS: _ENV_DEFAULT,
}

SETTING_DESCRIPTIONS: Dict[str, str] = {
    SETTING_SCREENSHOT_RETENTION_DAYS:
        "Days to keep screenshot images before automatic deletion; a legal "
        "hold keeps them longer. Set to 0 to keep them indefinitely.",
}

# Guard rails: a typo must not delete everything or keep it forever by accident.
_MIN_DAYS, _MAX_DAYS = 1, 3650


def retention_days(db: Session, org_id) -> Optional[int]:
    """Retention window for this organization, or ``None`` for "keep forever".

    ``None`` is returned for an explicit 0 so the caller can skip the sweep
    entirely rather than computing a cutoff of "now".
    """
    from app.settings import scope as settings_scope
    from database import models
    try:
        merged = settings_scope.resolve_effective(
            db, models.User(organization_id=org_id), SETTING_DEFAULTS)
        raw = merged.get(SETTING_SCREENSHOT_RETENTION_DAYS, _ENV_DEFAULT)
        days = int(str(raw).strip())
    except Exception:
        try:
            days = int(_ENV_DEFAULT)
        except (TypeError, ValueError):
            days = 30
    if days <= 0:
        return None
    return max(_MIN_DAYS, min(_MAX_DAYS, days))


def _held(db: Session):
    """Organizations and workers under an active legal hold.

    Raises if a hold table cannot be read, so a purge that cannot see the
    holds deletes nothing.
    """
    from app.workspace.audit_governance import AuditLegalHold
    from app.offboarding.models import LegalHold, OffboardingCase
    orgs = {oid for (oid,) in db.query(AuditLegalHold.organization_id)
            .filter(AuditLegalHold.released_at.is_(None))}
    rows = (db.query(LegalHold.worker_id, OffboardingCase.worker_id)
            .outerjoin(OffboardingCase, OffboardingCase.id == LegalHold.case_id)
            .filter(LegalHold.status == "active"))
    users = {w or c for w, c in rows} - {None}
    return orgs, users


def object_names(activity) -> set:
    """Stored objects a screenshot row points at, resolved as the image route
    does (a legacy base64 thumbnail held in the row has none)."""
    out = set()
    for v in (activity.file_path, activity.thumbnail):
        if not v or (not v.startswith(("/", "http")) and len(v) > 200):
            continue
        v = v.replace("\\", "/")
        out.add(v[len("/uploads/"):] if v.startswith("/uploads/") else v.rsplit("/", 1)[-1])
    return out


def purge_expired_screenshots(db: Session, org_ids=None, now=None) -> Dict[str, int]:
    """Remove screenshot images past each organization's retention window (R17).

    Skips organizations and workers under a legal hold. A row loses its image
    reference only once every object it points at is confirmed gone, so a
    failed delete is retried on the next run instead of leaving an orphan.
    The activity row itself stays: time and counts do not depend on the image.
    Timelapse MP4s left on disk by the removed Time Playback (task 1.3) follow
    the same window and holds. Logs counts only, never file names or content.
    """
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import or_
    from database import models
    from app.storage.service import SCREENSHOTS, remove_objects

    A = models.Activity
    held_orgs, held_users = _held(db)
    now = now or datetime.now(timezone.utc)
    if org_ids is None:
        org_ids = [oid for (oid,) in db.query(models.Organization.id)]
    out = {"cleared": 0, "kept": 0, "held": 0, "videos": 0}
    cutoffs = {}
    for oid in org_ids:
        days = retention_days(db, oid)
        if days is None:
            continue
        cutoffs[oid] = now - timedelta(days=days)
        rows = (db.query(A)
                .filter(A.organization_id == oid,
                        A.timestamp < now - timedelta(days=days),
                        or_(A.file_path.isnot(None), A.thumbnail.isnot(None)))
                .all())
        if oid in held_orgs:
            out["held"] += len(rows)
            continue
        due = [a for a in rows if a.user_id not in held_users]
        out["held"] += len(rows) - len(due)
        names = {a.id: object_names(a) for a in due}
        gone = remove_objects(SCREENSHOTS, sorted(set().union(*names.values()))) if due else set()
        for a in due:
            if names[a.id] <= gone:
                a.file_path = a.thumbnail = None
                out["cleared"] += 1
            else:
                out["kept"] += 1
        db.commit()
    out["videos"] = _purge_timelapses(cutoffs, held_orgs, held_users)
    print(f"[retention] screenshots cleared={out['cleared']} "
          f"delete_failed={out['kept']} on_hold={out['held']} "
          f"videos={out['videos']}", flush=True)
    return out


def _purge_timelapses(cutoffs, held_orgs, held_users) -> int:
    """Delete timelapse_{org}_{user}_{date}.mp4 files past their org's cutoff."""
    import re
    from datetime import date
    from app.storage import service
    folder = os.path.join(service.TRACKER_DATA_DIR, "timelapse")
    if not os.path.isdir(folder):
        return 0
    removed = 0
    for name in os.listdir(folder):
        m = re.fullmatch(r"timelapse_(\d+)_(\d+)_(\d{4}-\d{2}-\d{2})\.mp4", name)
        if not m:
            continue
        org, user, day = int(m[1]), int(m[2]), date.fromisoformat(m[3])
        if org not in cutoffs or org in held_orgs or user in held_users:
            continue
        if day < cutoffs[org].date():
            try:
                os.remove(os.path.join(folder, name))
                removed += 1
            except OSError:
                pass
    return removed
