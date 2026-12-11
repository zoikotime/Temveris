"""Task 3.6 (F16, AT16): input measurement off reads "not measured", and only
aggregates are ever stored or logged.

* Activity-log timeline rows of a worker without input measurement carry no
  counts, idle time or active/idle state; with it on they do.
* The profile summary says whether input is measured and gives no active or
  idle time when it is not.
* An upload carrying typed text, key codes or cursor positions in extra fields
  stores and logs none of them (X10, X11).
"""
from __future__ import annotations

import itertools
import logging
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(963000)
NOW = datetime.now(timezone.utc)
SECRET = "hunter2-TYPED-SECRET"


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


def _worker(engine, settings=None, clocked_in=True):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name=f"NM36-{oid}")); s.commit()
    for k, v in (settings or {}).items():
        s.add(models.AppSettings(organization_id=oid, key=k, value=v))
    w = models.User(name="nm36", email=f"nm36_{uuid.uuid4().hex}@x.com",
                    password="x", role="employee", is_active=True, organization_id=oid)
    s.add(w); s.commit()
    if clocked_in:
        s.add(models.ClockSession(user_id=w.id, organization_id=oid, is_active=True,
                                  clock_in_time=NOW - timedelta(hours=2)))
    s.add(models.Activity(user_id=w.id, organization_id=oid, timestamp=NOW - timedelta(hours=1),
                          mouse_clicks=5, key_presses=3, idle_seconds=40, is_active=True))
    s.commit()
    uid = w.id
    s.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'user_id': uid})}"}


def _activity_row(client, h):
    r = client.get("/api/activity-log/timeline?scope=self&types=activity", headers=h)
    assert r.status_code == 200, r.text
    [ev] = r.json()["events"]
    return ev


def test_timeline_rows_are_not_measured_with_input_off(client, engine):
    _, h = _worker(engine)
    ev = _activity_row(client, h)
    assert (ev["mouse_clicks"], ev["key_presses"], ev["idle_seconds"], ev["is_active"]) == (None,) * 4


def test_timeline_rows_carry_counts_with_input_on(client, engine):
    _, h = _worker(engine, {"track_mouse": "true"})
    ev = _activity_row(client, h)
    assert (ev["mouse_clicks"], ev["key_presses"]) == (5, 3)


def test_profile_summary_says_not_measured(client, engine):
    # Not clocked in: sqlite hands back a naive time for an open session,
    # which this route cannot subtract (Postgres returns an aware one).
    _, h = _worker(engine, clocked_in=False)
    today = client.get("/profile/productivity-summary", headers=h).json()["today"]
    assert today["input_measured"] is False
    assert today["active_seconds"] is None and today["idle_seconds"] is None

    _, h = _worker(engine, {"track_keyboard": "true"}, clocked_in=False)
    today = client.get("/profile/productivity-summary", headers=h).json()["today"]
    assert today["input_measured"] is True and isinstance(today["active_seconds"], int)


def test_raw_input_in_an_upload_is_neither_stored_nor_logged(client, engine, capsys, caplog):
    uid, h = _worker(engine, {"track_keyboard": "true", "track_mouse": "true"})
    caplog.set_level(logging.DEBUG)
    r = client.post("/tracking/screenshot", headers=h, json={
        "timestamp": NOW.isoformat(), "key_presses": 4, "mouse_clicks": 2,
        # What an altered agent might try to send: none of it has a field.
        "typed_text": SECRET, "keys": [SECRET, 65, 66], "key_sequence": SECRET,
        "cursor": {"x": 31337, "y": 42424}, "positions": [[31337, 42424]],
        "window_title": SECRET,
    })
    assert r.status_code == 200, r.text
    out = capsys.readouterr()
    logs = out.out + out.err + caplog.text
    assert SECRET not in logs and "31337" not in logs
    with engine.connect() as c:
        rows = c.execute(sa.text("SELECT * FROM activities WHERE user_id = :u"), {"u": uid}).fetchall()
    stored = " ".join(str(v) for row in rows for v in row)
    assert SECRET not in stored and "31337" not in stored
