"""
Temveris – Intelligence Engine Router
Burnout + team pulse, from clocked hours and breaks. Workflows, focus
sessions, context switches and the AI daily summary were built on browsing
and app history (scope X1-X5); the input-based Risk Users flags were an
activity score (scope X4). All were removed.

Every query is scoped to the caller's organization_id.
"""

from datetime import datetime, timezone
from typing import Optional


from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database.database import get_db
from app.auth.service import get_current_user
from database import models
from .burnout import compute_burnout
from app.commercial.enforcement import require_capability

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


# ─── helpers ──────────────────────────────────────────────────────────
def _gate_user_access(viewer: models.User, target_user_id: int):
    # Employees can only see their own intelligence; admins/HR/managers all see anyone.
    if viewer.role == "employee" and viewer.id != target_user_id:
        raise HTTPException(403, "Access denied")


def _get_user_in_org(db: Session, user_id: int, org_id: int) -> models.User:
    """Fetch a user only if they belong to the caller's org. Returns 404 otherwise."""
    user = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.organization_id == org_id,
    ).first()
    if not user:
        raise HTTPException(404, "User not found")
    return user


# ─── Workforce Intelligence ───────────────────────────────────────────
@router.get("/burnout",
            dependencies=[Depends(require_capability("activity.anomaly"))])
def get_burnout(
    user_id: int = Query(...),
    period_days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
    viewer: models.User = Depends(get_current_user),
):
    """Burnout risk report — explainable signals + 0..1 score."""
    _gate_user_access(viewer, user_id)
    _get_user_in_org(db, user_id, viewer.organization_id)
    report = compute_burnout(db, user_id, period_days=period_days)
    return report.as_dict()


# ─── Team-level aggregation (Phase 5) ─────────────────────────────────
@router.get("/team-pulse",
            dependencies=[Depends(require_capability("activity.anomaly"))])
def get_team_pulse(
    period_days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
    viewer: models.User = Depends(get_current_user),
):
    """Org-wide rollup: burnout band distribution and per-person burnout
    signals. No ranking by output or focus. Admin/HR only."""
    if viewer.role not in ("admin", "hr", "manager"):
        raise HTTPException(403, "Admin or HR access required")

    users = (
        db.query(models.User)
        .filter(models.User.organization_id == viewer.organization_id)
        .filter(models.User.is_active.is_(True))
        .filter(models.User.role.in_(("employee", "manager", "hr")))
        .all()
    )

    bands = {"low": 0, "moderate": 0, "high": 0}
    per_user = []
    now = datetime.now(timezone.utc)

    for u in users:
        burnout = compute_burnout(db, u.id, period_days=period_days, now=now)
        bands[burnout.risk_band] = bands.get(burnout.risk_band, 0) + 1
        per_user.append({
            "user_id":            u.id,
            "name":               u.name,
            "department":         u.department,
            "designation":        u.designation,
            "risk_band":          burnout.risk_band,
            "risk_score":         burnout.risk_score,
            "total_clocked_hours": burnout.metrics.get("total_clocked_hours", 0),
        })

    per_user.sort(key=lambda p: -p["risk_score"])

    return {
        "period_days": period_days,
        "team_size":   len(users),
        "bands":       bands,
        "elevated_count": bands["moderate"] + bands["high"],
        "people":      per_user,
    }
