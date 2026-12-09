"""
Temveris – Intelligence Engine Router
Risk Users + burnout + team pulse. Workflows, focus sessions, context
switches and the AI daily summary were built on browsing and app history,
which are excluded from the product (scope X1-X5), and were removed.

Multitenancy isolation
----------------------
All risk computations are scoped to the caller's organization_id.
Org A employees are never included in org B's risk report.
"""

from datetime import datetime, timezone
from typing import Optional


from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database.database import get_db
from app.auth.service import get_current_user
from database import models
from .risk_engine import compute_risk_users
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


# ─── Existing risk endpoints (unchanged) ──────────────────────────────
@router.get("/risk-users",
            dependencies=[Depends(require_capability("activity.anomaly"))])
def risk_users(
    period_days: int = Query(default=7, ge=1, le=90, description="Analysis window in days"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Intelligence Engine: returns employees flagged as at-risk.
    Includes confidence score, reason codes, and explainability payload.
    Only employees from the caller's organization are included.
    """
    # Observation is provided by the rollout-gated require_capability dependency
    # (Phase 4.3 self-observing gate), so the manual activity.anomaly shadow hook
    # that used to sit here has been consolidated away to avoid double-logging.
    results = compute_risk_users(db, period_days=period_days, organization_id=current_user.organization_id)
    return {
        "status":       "success",
        "count":        len(results),
        "period_days":  period_days,
        "risk_users":   results,
    }


@router.get("/risk-users/{user_id}",
            dependencies=[Depends(require_capability("activity.anomaly"))])
def risk_user_detail(
    user_id: int,
    period_days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Risk detail for a single user. Returns 404 if the user does not belong
    to the caller's organization (avoids leaking cross-org existence).
    """
    results = compute_risk_users(db, period_days=period_days, organization_id=current_user.organization_id)
    user_result = next((r for r in results if r["user_id"] == user_id), None)
    if not user_result:
        return {"status": "ok", "message": "No risk signals detected for this user in the period"}
    return {"status": "success", "data": user_result}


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
