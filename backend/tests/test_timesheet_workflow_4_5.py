"""Task 4.5 (F04, F09, R26, AT07): a worker submits a finished week; a reviewer
starts review, then approves, returns or rejects it; nobody reviews their own;
an approved week is locked until a reopen with a reason starts a new revision
and keeps the earlier decision.
"""
from __future__ import annotations

import importlib.util
import itertools
import pathlib
import uuid
from datetime import date, datetime

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import _tz
from database import models
from database.database import Base

TODAY = date(2026, 7, 15)                    # Wednesday
LAST_WEEK = "2026-07-08"                     # Mon 6 to Sun 12 July (Monday week start)
MON, SUN = date(2026, 7, 6), date(2026, 7, 12)
_org_seq = itertools.count(969000)


@pytest.fixture(scope="session", autouse=True)
def _all_tables(engine):
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(_tz, "local_date", lambda *a, **k: TODAY)


@pytest.fixture(scope="module")
def client(engine):
    import main
    return TestClient(main.app)


def _auth(user):
    from app.auth.service import create_access_token
    return {"Authorization": f"Bearer {create_access_token({'user_id': user.id})}"}


def _user(db, org, role="employee", team=None):
    u = models.User(name=f"{role}-{uuid.uuid4().hex[:4]}", email=f"t45_{uuid.uuid4().hex}@example.com",
                    password="x", role=role, is_active=True, organization_id=org, team=team)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _session(db, user, day, hours, open_=False):
    start = datetime(day.year, day.month, day.day, 4, 0)      # mid-morning local, any zone
    end = None if open_ else datetime(day.year, day.month, day.day, 4 + hours, 0)
    db.add(models.ClockSession(user_id=user.id, organization_id=user.organization_id,
                               clock_in_time=start, clock_out_time=end,
                               total_seconds=0 if open_ else hours * 3600, break_seconds=0))
    db.commit()


@pytest.fixture
def world(db):
    org = next(_org_seq)
    db.add(models.Organization(id=org, name=f"Org{org}"))
    db.flush()
    db.add(models.Team(organization_id=org, name="Alpha"))
    db.commit()
    w = {"org": org,
         "worker": _user(db, org, team="Alpha"),
         "peer": _user(db, org, team="Beta"),
         "admin": _user(db, org, "admin"),
         "hr": _user(db, org, "hr"),
         "manager": _user(db, org, "manager"),
         "other_manager": _user(db, org, "manager")}
    team = db.query(models.Team).filter_by(organization_id=org, name="Alpha").one()
    team.head_user_id = w["manager"].id
    db.add(models.Team(organization_id=org, name="Beta", head_user_id=w["other_manager"].id))
    db.commit()
    _session(db, w["worker"], MON, 6)
    _session(db, w["worker"], date(2026, 7, 7), 7)
    return w


def _submit(client, user, week=LAST_WEEK, **extra):
    return client.post("/timesheets/me/submit", json={"week": week, **extra}, headers=_auth(user))


def _decide(client, user, ts_id, decision, reason=None):
    return client.post(f"/timesheets/{ts_id}/decision", json={"decision": decision, "reason": reason},
                       headers=_auth(user))


# ── Draft and submit ─────────────────────────────────────────────────────────

def test_a_finished_week_is_submitted_with_what_was_recorded(client, world):
    me = client.get("/timesheets/me", params={"week": LAST_WEEK}, headers=_auth(world["worker"])).json()
    assert (me["status"], me["period_start"], me["period_end"], me["can_submit"]) == \
        ("draft", "2026-07-06", "2026-07-12", True)
    assert me["recorded"]["totals"]["total_seconds"] == 13 * 3600
    res = _submit(client, world["worker"], note="Two days on site")
    assert res.status_code == 200, res.text
    ts = res.json()
    assert (ts["status"], ts["revision"], ts["can_submit"]) == ("submitted", 1, False)
    assert ts["submitted"]["totals"]["total_seconds"] == 13 * 3600
    assert ts["revisions"][0]["note"] == "Two days on site"


def test_the_current_week_waits_until_it_has_ended(client, world):
    res = _submit(client, world["worker"], week=TODAY.isoformat())
    assert res.status_code == 409 and "once it has ended" in res.text


def test_an_open_session_blocks_submission(client, world, db):
    _session(db, world["worker"], SUN, 3, open_=True)
    res = _submit(client, world["worker"])
    assert res.status_code == 409 and "still open" in res.text


def test_a_submitted_week_cannot_be_submitted_twice(client, world):
    assert _submit(client, world["worker"]).status_code == 200
    assert _submit(client, world["worker"]).status_code == 409


# ── Review and decisions ─────────────────────────────────────────────────────

def test_review_then_approve_locks_the_week(client, world):
    ts = _submit(client, world["worker"]).json()
    queue = client.get("/timesheets", headers=_auth(world["admin"])).json()
    assert [t["id"] for t in queue] == [ts["id"]]
    res = client.post(f"/timesheets/{ts['id']}/start-review", headers=_auth(world["admin"]))
    assert res.json()["status"] == "in_review"
    res = _decide(client, world["admin"], ts["id"], "approved")
    assert res.status_code == 200, res.text
    out = res.json()
    assert (out["status"], out["locked"], out["actions"]) == ("approved", True, ["reopen"])
    assert out["revisions"][0]["decided_by"] == world["admin"].name
    me = client.get("/timesheets/me", params={"week": LAST_WEEK}, headers=_auth(world["worker"])).json()
    assert me["status"] == "approved" and "reopen" in me["next_step"]


def test_return_needs_a_reason_and_the_resubmission_is_a_new_revision(client, world):
    ts = _submit(client, world["worker"]).json()
    assert _decide(client, world["hr"], ts["id"], "returned").status_code == 400
    assert _decide(client, world["hr"], ts["id"], "returned", "Tuesday looks short").status_code == 200
    me = client.get("/timesheets/me", params={"week": LAST_WEEK}, headers=_auth(world["worker"])).json()
    assert me["status"] == "returned" and me["can_submit"]
    assert "Tuesday looks short" in me["next_step"]
    again = _submit(client, world["worker"]).json()
    assert (again["status"], again["revision"]) == ("submitted", 2)
    first, second = again["revisions"]
    assert (first["decision"], first["decision_reason"]) == ("returned", "Tuesday looks short")
    assert second["decision"] is None and second["submitted_at"]


def test_reject_needs_a_reason_and_tells_the_worker(client, world):
    ts = _submit(client, world["worker"]).json()
    assert _decide(client, world["admin"], ts["id"], "rejected", "  ").status_code == 400
    assert _decide(client, world["admin"], ts["id"], "rejected", "Not a working week").status_code == 200
    me = client.get("/timesheets/me", params={"week": LAST_WEEK}, headers=_auth(world["worker"])).json()
    assert me["status"] == "rejected" and me["locked"] and "Not a working week" in me["next_step"]


def test_approval_is_refused_when_the_time_changed_after_submission(client, world, db):
    ts = _submit(client, world["worker"]).json()
    _session(db, world["worker"], date(2026, 7, 8), 2)          # recorded after submission
    res = _decide(client, world["admin"], ts["id"], "approved")
    assert res.status_code == 409 and "changed after" in res.text
    detail = client.get(f"/timesheets/{ts['id']}", headers=_auth(world["admin"])).json()
    assert detail["changed_since_submission"] is True


# ── Who may review ───────────────────────────────────────────────────────────

def test_nobody_reviews_their_own_timesheet(client, world, db):
    _session(db, world["admin"], MON, 5)
    ts = _submit(client, world["admin"]).json()
    for path, body in ((f"/timesheets/{ts['id']}/start-review", None),
                       (f"/timesheets/{ts['id']}/decision", {"decision": "approved"})):
        res = client.post(path, json=body, headers=_auth(world["admin"]))
        assert res.status_code == 403 and "your own" in res.text
    assert ts["id"] not in [t["id"] for t in client.get("/timesheets", headers=_auth(world["admin"])).json()]
    assert _decide(client, world["hr"], ts["id"], "approved").status_code == 200   # a second reviewer


def test_unauthorized_reviewers_are_refused(client, world, db):
    ts = _submit(client, world["worker"]).json()
    assert _decide(client, world["peer"], ts["id"], "approved").status_code == 403
    assert client.get("/timesheets", headers=_auth(world["peer"])).status_code == 403
    assert _decide(client, world["other_manager"], ts["id"], "approved").status_code == 403
    assert client.get("/timesheets", headers=_auth(world["other_manager"])).json() == []
    stranger_org = next(_org_seq)
    db.add(models.Organization(id=stranger_org, name="Elsewhere"))
    db.commit()
    assert _decide(client, _user(db, stranger_org, "admin"), ts["id"], "approved").status_code == 404
    assert [t["id"] for t in client.get("/timesheets", headers=_auth(world["manager"])).json()] == [ts["id"]]
    assert _decide(client, world["manager"], ts["id"], "approved").status_code == 200


# ── Lock and reopen ──────────────────────────────────────────────────────────

def test_an_approved_week_is_locked_until_reopened_with_a_reason(client, world, db):
    adj = client.post(f"/employees/{world['worker'].id}/time-adjustments", headers=_auth(world["admin"]),
                      json={"date": "2026-07-12", "hours": 1, "reason": "Power cut on Sunday"})
    assert adj.status_code in (200, 201), adj.text
    ts = _submit(client, world["worker"]).json()
    assert _decide(client, world["admin"], ts["id"], "approved").status_code == 200

    blocked = [
        client.post(f"/employees/{world['worker'].id}/time-adjustments", headers=_auth(world["admin"]),
                    json={"date": "2026-07-10", "hours": 1, "reason": "Late correction"}),
        client.post(f"/employees/{world['worker'].id}/admin-clock", headers=_auth(world["admin"]),
                    json={"date": "2026-07-07", "clock_in_time": "09:00", "clock_out_time": "18:00"}),
        client.delete(f"/employees/time-adjustments/{adj.json()['id']}", headers=_auth(world["admin"])),
    ]
    assert [r.status_code for r in blocked] == [409, 409, 409]
    assert "locked" in blocked[0].text

    assert client.post(f"/timesheets/{ts['id']}/reopen", json={"reason": " "},
                       headers=_auth(world["admin"])).status_code == 400
    res = client.post(f"/timesheets/{ts['id']}/reopen", json={"reason": "Missed a site visit"},
                      headers=_auth(world["admin"]))
    assert res.status_code == 200, res.text
    out = res.json()
    assert (out["status"], out["revision"], out["locked"]) == ("draft", 2, False)
    first, second = out["revisions"]
    assert (first["decision"], first["decided_by"]) == ("approved", world["admin"].name)
    assert (second["reopen_reason"], second["decision"]) == ("Missed a site visit", None)
    assert client.post(f"/employees/{world['worker'].id}/time-adjustments", headers=_auth(world["admin"]),
                       json={"date": "2026-07-10", "hours": 1, "reason": "Site visit"}).status_code in (200, 201)
    me = client.get("/timesheets/me", params={"week": LAST_WEEK}, headers=_auth(world["worker"])).json()
    assert "Missed a site visit" in me["next_step"] and me["can_submit"]
    again = _submit(client, world["worker"]).json()
    assert again["revision"] == 2 and again["submitted"]["totals"]["total_seconds"] == 15 * 3600


def test_only_a_decided_week_can_be_reopened(client, world):
    ts = _submit(client, world["worker"]).json()
    res = client.post(f"/timesheets/{ts['id']}/reopen", json={"reason": "x"}, headers=_auth(world["admin"]))
    assert res.status_code == 409


# ── Leave: no self-approval either (R26) ─────────────────────────────────────

def test_an_admin_cannot_decide_their_own_leave(client, world, db):
    r = models.LeaveRequest(user_id=world["admin"].id, organization_id=world["org"],
                            leave_type="Unpaid Leave", from_date=datetime(2026, 8, 3),
                            to_date=datetime(2026, 8, 3), description="t", status="submitted")
    db.add(r)
    db.commit()
    res = client.put(f"/leave/{r.id}/status", json={"status": "approved"}, headers=_auth(world["admin"]))
    assert res.status_code == 403 and "your own" in res.text


# ── Schema ───────────────────────────────────────────────────────────────────

def test_the_purge_covers_the_new_tables():
    from app.org.deletion_service import OPERATIONAL_TABLES
    order = list(OPERATIONAL_TABLES)
    assert order.index("timesheet_revisions") < order.index("timesheets")
    assert "leave_policy_versions" in order


def test_migration_creates_the_tables():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    eng = sa.create_engine("sqlite://")
    t = Base.metadata.tables
    Base.metadata.create_all(eng, tables=[t["organizations"], t["users"]])
    path = (pathlib.Path(__file__).parents[1] / "alembic" / "versions"
            / "9c7d8e9f0a1b_timesheet_workflow.py")
    spec = importlib.util.spec_from_file_location("mig_9c7d", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with eng.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            mod.upgrade()
    insp = sa.inspect(eng)
    assert {"timesheets", "timesheet_revisions"} <= set(insp.get_table_names())
    uniques = {u["name"] for u in insp.get_unique_constraints("timesheets")}
    assert "uq_timesheets_user_period" in uniques
