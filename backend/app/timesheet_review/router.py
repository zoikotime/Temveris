"""Timesheet review workflow (task 4.5: F04, F09, R26, AT07).

A timesheet is one worker's week, starting on the workspace's week-start day.
The worker submits a finished week. A reviewer (admin or HR for the whole
workspace, a manager for the teams they head) starts review, then approves,
returns or rejects it. Nobody reviews their own timesheet, so an owner's or
admin's week needs a second reviewer.

Each submission is a revision that keeps what was submitted and the decision
on it. Approved and rejected weeks are locked: the admin routes that change
recorded time refuse them (``assert_time_editable``) until an authorized
reopen, which needs a reason and starts the next revision. The earlier
decision stays as it was.

ponytail: an exported week will need a correction batch linked to its export;
there is no export yet (external handoff, task 5.3), so nothing to link.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import _tz
from app._time_adjustments import adjustment_seconds_for_day
from app._worked import session_worked_seconds
from app.auth.service import get_current_user
from database import models
from database.database import get_db

router = APIRouter(prefix="/timesheets", tags=["Timesheets"])

DRAFT, SUBMITTED, IN_REVIEW = "draft", "submitted", "in_review"
APPROVED, RETURNED, REJECTED = "approved", "returned", "rejected"
LOCKED = (APPROVED, REJECTED)
REVIEWER_ROLES = ("admin", "hr", "manager")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _week_of(db: Session, org_id, day: date):
    from app.schedule_policy import week_start_date
    start = week_start_date(db, org_id, day)
    return start, start + timedelta(days=6)


def _parse_day(raw: Optional[str], db: Session, org_id) -> date:
    if not raw:
        return _tz.local_date(db, org_id)
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        raise HTTPException(400, "week must be a date, YYYY-MM-DD")


# ── The week as recorded ─────────────────────────────────────────────────────

def week_figures(db: Session, user, start: date, end: date) -> dict:
    """The week as recorded now: for each local day, worked time by the shared
    session rule, admin adjustments, forgotten clock-outs and sessions still
    open. A session belongs to the local day it started on."""
    org = user.organization_id
    zone = _tz.org_timezone(db, org)
    lo, _ = _tz.local_day_bounds(db, org, start)
    _, hi = _tz.local_day_bounds(db, org, end)
    sessions = db.query(models.ClockSession).filter(
        models.ClockSession.user_id == user.id,
        models.ClockSession.clock_in_time >= lo,
        models.ClockSession.clock_in_time < hi).all()
    days, totals = [], {"worked_seconds": 0, "adjustment_seconds": 0,
                        "total_seconds": 0, "missing_punches": 0}
    open_sessions = 0
    for i in range((end - start).days + 1):
        d = start + timedelta(days=i)
        mine = [s for s in sessions if _aware(s.clock_in_time).astimezone(zone).date() == d]
        worked = sum(session_worked_seconds(s) for s in mine)
        adjusted = int(adjustment_seconds_for_day(db, user.id, d) or 0)
        missing = sum(1 for s in mine if s.clock_out_missing)
        open_sessions += sum(1 for s in mine if s.clock_out_time is None and not s.clock_out_missing)
        day = {"date": d.isoformat(), "worked_seconds": worked, "adjustment_seconds": adjusted,
               "total_seconds": worked + adjusted, "missing_punches": missing}
        days.append(day)
        for k in totals:
            totals[k] += day[k]
    return {"days": days, "totals": totals, "open_sessions": open_sessions}


def _comparable(figures: Optional[dict]):
    return None if figures is None else (figures.get("days"), figures.get("totals"))


# ── Lock ─────────────────────────────────────────────────────────────────────

def assert_time_editable(db: Session, user_id: int, day) -> None:
    """Refuse a change to recorded time inside an approved or rejected week.
    Called by every admin route that rewrites a past day's time."""
    if day is None:
        return
    if isinstance(day, datetime):
        day = day.date()
    ts = db.query(models.Timesheet).filter(
        models.Timesheet.user_id == user_id,
        models.Timesheet.period_start <= day,
        models.Timesheet.period_end >= day,
        models.Timesheet.status.in_(LOCKED)).first()
    if ts:
        raise HTTPException(409, (
            f"The timesheet for {ts.period_start:%d %b} to {ts.period_end:%d %b %Y} is "
            f"{ts.status} and locked. Reopen it with a reason before changing its time."))


# ── Authorization ────────────────────────────────────────────────────────────

def _review_scope(db: Session, viewer):
    """None: every worker in the viewer's workspace (admin, HR). Otherwise the
    worker ids a manager reviews: the teams they head."""
    from app.screenshots.router import _reviewable_user_ids
    return _reviewable_user_ids(db, viewer)


def _for_review(db: Session, viewer, ts_id: int, lock: bool = False):
    """The timesheet, if ``viewer`` may review it: a reviewer role, the same
    workspace, in scope, and never their own."""
    q = db.query(models.Timesheet).filter(
        models.Timesheet.id == ts_id,
        models.Timesheet.organization_id == viewer.organization_id)
    ts = (q.with_for_update() if lock else q).first()
    if ts is None:
        raise HTTPException(404, "Timesheet not found")
    if (viewer.role or "").lower() not in REVIEWER_ROLES:
        raise HTTPException(403, "Only an admin, HR or the worker's manager can review timesheets")
    if ts.user_id == viewer.id:
        raise HTTPException(403, "You cannot review your own timesheet. Another reviewer must.")
    scope = _review_scope(db, viewer)
    if scope is not None and ts.user_id not in scope:
        raise HTTPException(403, "This worker is not in a team you manage")
    return ts


# ── Views ────────────────────────────────────────────────────────────────────

def _revisions(db: Session, ts) -> list:
    if ts is None:
        return []
    return (db.query(models.TimesheetRevision)
            .filter(models.TimesheetRevision.timesheet_id == ts.id)
            .order_by(models.TimesheetRevision.revision).all())


def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.query(models.User.id, models.User.name).filter(models.User.id.in_(ids)))


def _iso(dt):
    return _aware(dt).isoformat() if dt else None


def _next_step(status: str, current) -> str:
    """What the worker can do now (the correction route)."""
    reason = lambda attr: (getattr(current, attr, None) or "").strip()  # noqa: E731
    if status == DRAFT and current is not None and reason("reopen_reason"):
        return (f"Reopened: {reason('reopen_reason')}. Check the week's time, "
                f"then submit it again.")
    return {
        DRAFT:     "Not submitted yet.",
        SUBMITTED: "Submitted. Waiting for a reviewer.",
        IN_REVIEW: "A reviewer is checking this week.",
        APPROVED:  ("Approved and locked. If something is wrong, ask your reviewer "
                    "to reopen it with a reason."),
        RETURNED:  (f"Returned: {reason('decision_reason')}. Ask your admin to correct "
                    f"the time if needed, then submit the week again."),
        REJECTED:  (f"Rejected: {reason('decision_reason')}. Ask your reviewer to reopen "
                    f"it if it should be corrected."),
    }[status]


def _view(db: Session, owner, ts, start: date, end: date, viewer) -> dict:
    revs = _revisions(db, ts)
    current = revs[-1] if revs else None
    status = ts.status if ts else DRAFT
    live = week_figures(db, owner, start, end)
    submitted = json.loads(current.snapshot) if current and current.snapshot else None
    if status in (DRAFT, RETURNED):
        submitted = None          # being prepared again: the recorded week is what counts
    today = _tz.local_date(db, owner.organization_id)
    blocker = None
    if status not in (DRAFT, RETURNED):
        blocker = f"This week is {status.replace('_', ' ')}."
    elif end >= today:
        blocker = "You can submit this week once it has ended."
    elif live["open_sessions"]:
        blocker = "A session this week is still open. Clock out first."
    names = _names(db, [r.submitted_by for r in revs] + [r.decided_by for r in revs]
                   + [r.reopened_by for r in revs] + [r.review_started_by for r in revs])
    actions = []
    if viewer.id != owner.id and (viewer.role or "").lower() in REVIEWER_ROLES and ts is not None:
        actions = {SUBMITTED: ["start_review", "approve", "return", "reject"],
                   IN_REVIEW: ["approve", "return", "reject"],
                   APPROVED: ["reopen"], REJECTED: ["reopen"]}.get(status, [])
    return {
        "id":            ts.id if ts else None,
        "user_id":       owner.id,
        "user_name":     owner.name,
        "period_start":  start.isoformat(),
        "period_end":    end.isoformat(),
        "status":        status,
        "revision":      ts.revision if ts else 1,
        "locked":        status in LOCKED,
        "recorded":      live,
        "submitted":     submitted,
        "changed_since_submission": (submitted is not None
                                     and _comparable(submitted) != _comparable(live)),
        "can_submit":    viewer.id == owner.id and blocker is None,
        "submit_blocker": blocker,
        "next_step":     _next_step(status, current),
        "actions":       actions,
        "revisions": [{
            "revision":          r.revision,
            "note":              r.note,
            "submitted_at":      _iso(r.submitted_at),
            "submitted_by":      names.get(r.submitted_by),
            "review_started_at": _iso(r.review_started_at),
            "review_started_by": names.get(r.review_started_by),
            "decision":          r.decision,
            "decision_reason":   r.decision_reason,
            "decided_at":        _iso(r.decided_at),
            "decided_by":        names.get(r.decided_by),
            "reopen_reason":     r.reopen_reason,
            "reopened_at":       _iso(r.reopened_at),
            "reopened_by":       names.get(r.reopened_by),
            "totals":            (json.loads(r.snapshot)["totals"] if r.snapshot else None),
        } for r in revs],
    }


def _audit(db: Session, actor, action: str, ts, payload: dict, *, before: str,
           reason: Optional[str] = None, outcome: Optional[str] = None) -> None:
    """One audit row per step; version, outcome and reason are evidence fields (5.1)."""
    db.add(models.AuditLog(
        organization_id=actor.organization_id, actor_id=actor.id, target_id=ts.user_id,
        entity="Timesheet", action=action,
        payload={"timesheet_id": ts.id, "period_start": ts.period_start.isoformat(),
                 "revision": ts.revision, **payload},
        record_version=ts.revision, previous_version=(ts.revision - 1) or None,
        delta={"status": [before, ts.status]}, outcome=outcome or ts.status, reason=reason or None))


def _current(db: Session, ts):
    return (db.query(models.TimesheetRevision)
            .filter(models.TimesheetRevision.timesheet_id == ts.id,
                    models.TimesheetRevision.revision == ts.revision).first())


# ── Worker ───────────────────────────────────────────────────────────────────

class SubmitBody(BaseModel):
    week: Optional[str] = None
    note: Optional[str] = None


@router.get("/me")
def my_timesheet(week: Optional[str] = Query(None, description="Any date in the week"),
                 db: Session = Depends(get_db), user=Depends(get_current_user)):
    start, end = _week_of(db, user.organization_id, _parse_day(week, db, user.organization_id))
    ts = db.query(models.Timesheet).filter(models.Timesheet.user_id == user.id,
                                           models.Timesheet.period_start == start).first()
    return _view(db, user, ts, start, end, user)


@router.post("/me/submit")
def submit_my_timesheet(body: SubmitBody, db: Session = Depends(get_db),
                        user=Depends(get_current_user)):
    org = user.organization_id
    if org is None:
        raise HTTPException(400, "A timesheet belongs to a workspace")
    start, end = _week_of(db, org, _parse_day(body.week, db, org))
    ts = (db.query(models.Timesheet)
          .filter(models.Timesheet.user_id == user.id, models.Timesheet.period_start == start)
          .with_for_update().first())
    if ts is None:
        ts = models.Timesheet(organization_id=org, user_id=user.id, period_start=start,
                              period_end=end, status=DRAFT, revision=1)
        db.add(ts)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This week is already being submitted. Refresh and try again.")
    view = _view(db, user, ts, start, end, user)
    if not view["can_submit"]:
        raise HTTPException(409, view["submit_blocker"])

    before = ts.status
    rev = _current(db, ts)
    if rev is not None and rev.submitted_at is not None:     # decided or returned: next revision
        ts.revision += 1
        rev = None
    if rev is None:
        rev = models.TimesheetRevision(organization_id=org, timesheet_id=ts.id,
                                       revision=ts.revision)
        db.add(rev)
    figures = view["recorded"]
    rev.snapshot = json.dumps({"days": figures["days"], "totals": figures["totals"]})
    rev.note = (body.note or "").strip() or None
    rev.submitted_by, rev.submitted_at = user.id, _now()
    ts.status = SUBMITTED
    _audit(db, user, "TimesheetSubmitted", ts, {"totals": figures["totals"]},
           before=before, reason=rev.note)
    db.commit()
    return _view(db, user, ts, start, end, user)


# ── Reviewer ─────────────────────────────────────────────────────────────────

class DecisionBody(BaseModel):
    decision: str
    reason: Optional[str] = None


class ReasonBody(BaseModel):
    reason: str


@router.get("")
def list_timesheets(status: Optional[str] = Query("submitted,in_review",
                                                  description="Comma-separated statuses"),
                    db: Session = Depends(get_db), viewer=Depends(get_current_user)):
    """Timesheets this reviewer may decide, oldest week first; never their own."""
    if (viewer.role or "").lower() not in REVIEWER_ROLES:
        raise HTTPException(403, "Only an admin, HR or a manager can review timesheets")
    q = db.query(models.Timesheet).filter(
        models.Timesheet.organization_id == viewer.organization_id,
        models.Timesheet.user_id != viewer.id)
    wanted = [s.strip() for s in (status or "").split(",") if s.strip()]
    if wanted:
        q = q.filter(models.Timesheet.status.in_(wanted))
    scope = _review_scope(db, viewer)
    if scope is not None:
        q = q.filter(models.Timesheet.user_id.in_(scope or {-1}))
    rows = q.order_by(models.Timesheet.period_start, models.Timesheet.id).limit(500).all()
    names = _names(db, [t.user_id for t in rows])
    out = []
    for t in rows:
        rev = _current(db, t)
        out.append({
            "id": t.id, "user_id": t.user_id, "user_name": names.get(t.user_id),
            "period_start": t.period_start.isoformat(), "period_end": t.period_end.isoformat(),
            "status": t.status, "revision": t.revision,
            "submitted_at": _iso(rev.submitted_at) if rev else None,
            "totals": json.loads(rev.snapshot)["totals"] if rev and rev.snapshot else None,
        })
    return out


@router.get("/{ts_id}")
def get_timesheet(ts_id: int, db: Session = Depends(get_db), viewer=Depends(get_current_user)):
    ts = db.query(models.Timesheet).filter(
        models.Timesheet.id == ts_id,
        models.Timesheet.organization_id == viewer.organization_id).first()
    if ts is None:
        raise HTTPException(404, "Timesheet not found")
    if ts.user_id != viewer.id:
        ts = _for_review(db, viewer, ts_id)
    owner = db.query(models.User).filter(models.User.id == ts.user_id).first()
    return _view(db, owner, ts, ts.period_start, ts.period_end, viewer)


def _done(db: Session, ts, viewer) -> dict:
    db.commit()
    owner = db.query(models.User).filter(models.User.id == ts.user_id).first()
    return _view(db, owner, ts, ts.period_start, ts.period_end, viewer)


@router.post("/{ts_id}/start-review")
def start_review(ts_id: int, db: Session = Depends(get_db), viewer=Depends(get_current_user)):
    ts = _for_review(db, viewer, ts_id, lock=True)
    if ts.status != SUBMITTED:
        raise HTTPException(409, f"Only a submitted timesheet can go into review; this one is {ts.status}.")
    rev = _current(db, ts)
    rev.review_started_by, rev.review_started_at = viewer.id, _now()
    ts.status = IN_REVIEW
    _audit(db, viewer, "TimesheetReviewStarted", ts, {}, before=SUBMITTED)
    return _done(db, ts, viewer)


@router.post("/{ts_id}/decision")
def decide(ts_id: int, body: DecisionBody, db: Session = Depends(get_db),
           viewer=Depends(get_current_user)):
    decision = (body.decision or "").strip().lower()
    if decision not in (APPROVED, RETURNED, REJECTED):
        raise HTTPException(400, "decision must be approved, returned or rejected")
    reason = (body.reason or "").strip()
    if decision != APPROVED and not reason:
        raise HTTPException(400, f"A reason is required to mark a timesheet {decision}.")
    ts = _for_review(db, viewer, ts_id, lock=True)
    if ts.status not in (SUBMITTED, IN_REVIEW):
        raise HTTPException(409, f"This timesheet is {ts.status}; it has no decision pending.")
    rev = _current(db, ts)
    owner = db.query(models.User).filter(models.User.id == ts.user_id).first()
    if decision == APPROVED:
        live = week_figures(db, owner, ts.period_start, ts.period_end)
        if _comparable(json.loads(rev.snapshot)) != _comparable(live):
            raise HTTPException(409, "The recorded time changed after this week was submitted. "
                                     "Return it so the worker can submit it again.")
    if rev.review_started_at is None:
        rev.review_started_by, rev.review_started_at = viewer.id, _now()
    rev.decision, rev.decision_reason = decision, reason or None
    rev.decided_by, rev.decided_at = viewer.id, _now()
    before, ts.status = ts.status, decision
    _audit(db, viewer, {"approved": "TimesheetApproved", "returned": "TimesheetReturned",
                        "rejected": "TimesheetRejected"}[decision], ts, {"reason": reason or None},
           before=before, reason=reason)
    return _done(db, ts, viewer)


@router.post("/{ts_id}/reopen")
def reopen(ts_id: int, body: ReasonBody, db: Session = Depends(get_db),
           viewer=Depends(get_current_user)):
    reason = (body.reason or "").strip()
    if not reason:
        raise HTTPException(400, "A reason is required to reopen a timesheet.")
    ts = _for_review(db, viewer, ts_id, lock=True)
    if ts.status not in LOCKED:
        raise HTTPException(409, f"Only an approved or rejected timesheet can be reopened; this one is {ts.status}.")
    ts.revision += 1
    db.add(models.TimesheetRevision(
        organization_id=ts.organization_id, timesheet_id=ts.id, revision=ts.revision,
        reopen_reason=reason, reopened_by=viewer.id, reopened_at=_now()))
    before, ts.status = ts.status, DRAFT
    _audit(db, viewer, "TimesheetReopened", ts, {"reason": reason}, before=before, reason=reason,
           outcome="reopened")
    return _done(db, ts, viewer)
