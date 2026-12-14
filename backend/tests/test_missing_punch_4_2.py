"""Task 4.2 (R18, R19, D9; AT03/AT04): missing activity and missing punches
never invent or cut worked time.

* A session left open from an earlier local day gets a MISSING PUNCH flag. No
  clock-out is written, it is no longer the worker's open session, and it
  counts zero until an admin sets the real clock-out. A worker whose agent is
  still reporting (a night shift) is left open.
* Clock-in closes the worker's own forgotten session so a new day can start.
* Clock-out keeps the whole session, even one that began before midnight.
* Offline gaps are recorded, never deducted.
* A silent agent no longer closes the session; the team view flags it.
"""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import _tz
from app._worked import session_worked_seconds
from app.employees import router as er
from database import models
from database.database import Base

_ids = itertools.count(966000)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def db(engine):
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def _worker(db, role="employee"):
    from app.auth.service import create_access_token
    oid = next(_ids)
    db.add(models.Organization(id=oid, name=f"MP42-{oid}"))
    w = models.User(name="mp42", email=f"mp42_{uuid.uuid4().hex}@x.com", password="x",
                    role=role, is_active=True, organization_id=oid)
    db.add(w); db.commit()
    return w, {"Authorization": f"Bearer {create_access_token({'user_id': w.id})}",
               "X-Client-Type": "desktop"}


def _today_start(db, oid):
    return _tz.local_day_bounds(db, oid, _tz.local_date(db, oid))[0]


def _open(db, w, clock_in):
    s = models.ClockSession(user_id=w.id, organization_id=w.organization_id,
                            clock_in_time=clock_in, is_active=True)
    db.add(s); db.commit()
    return s


def _heartbeat(db, w, at):
    db.add(models.LiveStatus(user_id=w.id, organization_id=w.organization_id, updated_at=at))
    db.commit()


def test_a_forgotten_session_is_flagged_and_counts_nothing(client, db):
    w, h = _worker(db)
    s = _open(db, w, _today_start(db, w.organization_id) - timedelta(days=1, hours=-9))
    er._flag_missing_punches(db, org_id=w.organization_id)
    db.refresh(s)
    assert s.clock_out_missing is True and s.total_seconds == 0
    assert s.clock_out_time is None                  # no departure invented
    assert session_worked_seconds(s) == 0
    from app.clock_session_boundary.models import ClockSessionBoundaryEvent
    assert db.query(ClockSessionBoundaryEvent).filter_by(session_id=s.id).count() == 0
    # It is not the worker's open session any more.
    assert client.post("/employees/clock-out", headers=h).json()["success"] is False
    me = client.get("/employees/me", headers=h).json()
    assert not me.get("clocked_in") and not me.get("session_id")


def test_a_night_shift_with_a_live_agent_stays_open(db):
    w, _ = _worker(db)
    start = _today_start(db, w.organization_id)
    s = _open(db, w, start - timedelta(hours=2))
    _heartbeat(db, w, start + timedelta(minutes=1))
    er._flag_missing_punches(db, org_id=w.organization_id)
    db.refresh(s)
    assert s.clock_out_time is None and not s.clock_out_missing


def test_clock_in_closes_the_workers_own_forgotten_session(client, db):
    w, h = _worker(db)
    start = _today_start(db, w.organization_id)
    old = _open(db, w, start - timedelta(days=1, hours=-9))
    _heartbeat(db, w, datetime.now(timezone.utc))    # live agent does not block it
    r = client.post("/employees/clock-in", headers=h)
    assert r.json()["success"] is True, r.text
    db.expire_all()
    old = db.get(models.ClockSession, old.id)
    assert old.clock_out_missing is True and old.clock_out_time is None
    # The new session sits beside the missing punch; the index allows it.
    assert db.query(models.ClockSession).filter(
        models.ClockSession.user_id == w.id, models.ClockSession.open_()).count() == 1


def test_clock_out_keeps_a_session_that_began_before_midnight(client, db):
    w, h = _worker(db)
    clock_in = _today_start(db, w.organization_id) - timedelta(hours=2)
    s = _open(db, w, clock_in)
    r = client.post("/employees/clock-out", headers=h)
    assert r.json()["success"] is True, r.text
    db.expire_all()
    s = db.get(models.ClockSession, s.id)
    assert not s.clock_out_missing
    assert s.total_seconds >= 2 * 3600                # not cut at midnight


def test_an_admin_set_clock_out_resolves_the_flag(client, db):
    admin, ah = _worker(db, role="admin")
    w = models.User(name="mp42w", email=f"mp42w_{uuid.uuid4().hex}@x.com", password="x",
                    role="employee", is_active=True, organization_id=admin.organization_id)
    db.add(w); db.commit()
    day = _tz.local_date(db, admin.organization_id) - timedelta(days=2)
    day_start, _ = _tz.local_day_bounds(db, admin.organization_id, day)
    s = _open(db, w, day_start + timedelta(hours=9))
    er._flag_missing_punches(db, org_id=admin.organization_id)
    r = client.post(f"/employees/{w.id}/admin-clock", headers=ah,
                    json={"date": day.isoformat(), "clock_out_time": "17:00"})
    assert r.status_code == 200, r.text
    db.expire_all()
    s = db.get(models.ClockSession, s.id)
    assert s.clock_out_missing is False
    assert session_worked_seconds(s) == 8 * 3600


def test_offline_time_is_not_deducted():
    now = datetime.now(timezone.utc)
    s = models.ClockSession(clock_in_time=now - timedelta(hours=8), clock_out_time=now,
                            total_seconds=0, break_seconds=1800, offline_seconds=3600,
                            clock_out_missing=False)
    assert session_worked_seconds(s) == 8 * 3600 - 1800


def test_a_silent_agent_is_flagged_not_clocked_out(db):
    assert not hasattr(er, "_auto_close_abandoned_sessions")
    from app.settings.router import DEFAULTS
    assert "disconnect_detection_enabled" not in DEFAULTS

    w, _ = _worker(db)
    org = db.get(models.Organization, w.organization_id)
    s = _open(db, w, datetime.now(timezone.utc) - timedelta(minutes=50))
    _heartbeat(db, w, datetime.now(timezone.utc) - timedelta(minutes=40))
    out = er.team_status(background_tasks=BackgroundTasks(), db=db, current_org=org)
    rows = out if isinstance(out, list) else out.get("employees", out.get("team", []))
    [row] = [r for r in rows if r["id"] == w.id]
    assert row["status"] == "Working"
    assert row["agent_silent_since"] is not None
    db.refresh(s)
    assert s.clock_out_time is None
