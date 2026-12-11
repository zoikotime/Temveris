"""Task 3.3 (R8): the upload endpoint enforces the worker's capture policy and
break state, whatever the client sends.

* Screenshots off: the image is dropped. Mouse or keyboard off: those counts
  are zeroed. Both input switches off: OS active/idle time is dropped and the
  row is neither flagged idle nor scored.
* Everything off: nothing is stored.
* On a break: refused like off the clock.
"""
from __future__ import annotations

import base64
import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(961000)
NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


def _worker(engine, settings=None, on_break=False):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name=f"UP33-{oid}")); s.commit()
    for k, v in (settings or {}).items():
        s.add(models.AppSettings(organization_id=oid, key=k, value=v))
    w = models.User(name="up33", email=f"up33_{uuid.uuid4().hex}@x.com",
                    password="x", role="employee", is_active=True, organization_id=oid)
    s.add(w); s.commit()
    cs = models.ClockSession(user_id=w.id, organization_id=oid, is_active=True,
                             clock_in_time=NOW - timedelta(hours=1))
    s.add(cs); s.commit()
    if on_break:
        s.add(models.BreakSession(user_id=w.id, session_id=cs.id, organization_id=oid,
                                  break_start=NOW - timedelta(minutes=5)))
        s.commit()
    uid = w.id
    s.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'user_id': uid})}"}


def _upload(client, h):
    return client.post("/tracking/screenshot", headers=h, json={
        "image": base64.b64encode(uuid.uuid4().bytes * 20).decode(),
        "timestamp": NOW.isoformat(),
        "mouse_clicks": 5, "mouse_moves": 4, "mouse_scrolls": 3, "key_presses": 7,
        "active_seconds": 20, "interval_seconds": 60, "idle_seconds": 999,
    })


def _rows(engine, uid):
    with engine.connect() as c:
        return c.execute(sa.text(
            "SELECT file_path, mouse_clicks, key_presses, idle_seconds, is_active "
            "FROM activities WHERE user_id = :u"), {"u": uid}).fetchall()


def test_everything_off_stores_nothing(client, engine):
    uid, h = _worker(engine)
    r = _upload(client, h)
    assert r.status_code == 200 and r.json() == {"status": "nothing_recorded"}
    assert _rows(engine, uid) == []


def test_keyboard_only_drops_image_and_mouse(client, engine):
    uid, h = _worker(engine, {"track_keyboard": "true"})
    assert _upload(client, h).status_code == 200
    [(file_path, clicks, keys, _idle, _active)] = _rows(engine, uid)
    assert file_path is None and clicks == 0 and keys == 7


def test_screenshots_only_drop_input_and_make_no_idle_claim(client, engine):
    uid, h = _worker(engine, {"screenshot_enabled": "true"})
    assert _upload(client, h).status_code == 200
    [(file_path, clicks, keys, idle, active)] = _rows(engine, uid)
    assert file_path and clicks == 0 and keys == 0
    assert idle == 0 and active in (True, 1)


def test_employee_override_switches_screenshots_off(client, engine):
    uid, h = _worker(engine, {"screenshot_enabled": "true", "track_mouse": "true"})
    from sqlalchemy.orm import sessionmaker
    s = sessionmaker(bind=engine)()
    oid = s.get(models.User, uid).organization_id
    s.add(models.AppSettings(organization_id=oid, user_id=uid,
                             key="screenshot_enabled", value="false"))
    s.commit(); s.close()
    assert _upload(client, h).status_code == 200
    [(file_path, clicks, keys, _idle, _active)] = _rows(engine, uid)
    assert file_path is None and clicks == 5 and keys == 0


def test_on_break_is_refused(client, engine):
    uid, h = _worker(engine, {"screenshot_enabled": "true", "track_keyboard": "true"},
                     on_break=True)
    r = _upload(client, h)
    assert r.status_code == 403 and "break" in r.text.lower()
    assert _rows(engine, uid) == []
