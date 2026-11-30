"""Task 1.7 (R11): no anonymous or off-clock telemetry.

* POST /api/track (legacy multipart ingest, optional auth) is removed.
* Every ingest endpoint needs a logged-in worker with an open clock session.
  /tracking/sync and /tracking/heartbeat still answer the clock-status poll
  off the clock, but store nothing.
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

_ids = itertools.count(955000)
SECRET = "SECRET-OFFCLOCK-TITLE"
NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def u(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name="IN17")); s.commit()
    out = {}
    for key in ("off", "on"):
        w = models.User(name=f"in17 {key}", email=f"in17_{key}_{uuid.uuid4().hex}@x.com",
                        password="x", role="employee", is_active=True, organization_id=oid)
        s.add(w); s.commit()
        out[key] = {"id": w.id, "h": {"Authorization": f"Bearer {create_access_token({'user_id': w.id})}"}}
    s.add(models.ClockSession(user_id=out["on"]["id"], organization_id=oid, is_active=True,
                              clock_in_time=NOW - timedelta(hours=1)))
    s.commit(); s.close()
    return out


def _count(engine, table, user_id):
    with engine.connect() as c:
        return c.execute(sa.text(f"SELECT COUNT(*) FROM {table} WHERE user_id = :u"),
                         {"u": user_id}).scalar()


INGEST = [
    ("/tracking/sync", {"app_name": "x", "window_title": SECRET}),
    ("/tracking/heartbeat", {"app_name": "x", "window_title": SECRET}),
    ("/tracking/screenshot", {"image": "", "timestamp": NOW.isoformat()}),
    ("/browser/heartbeat", {"url": "https://example.test/secret", "tab_title": SECRET}),
    ("/browser/event", {"url": "https://example.test/secret", "tab_title": SECRET,
                        "started_at": (NOW - timedelta(minutes=5)).isoformat(),
                        "ended_at": NOW.isoformat()}),
]
TABLES = ("live_statuses", "app_sessions", "activities", "browser_activities")


def test_api_track_is_gone(client, u, engine):
    import main
    assert [r.path for r in main.app.routes if getattr(r, "path", "") == "/api/track"] == []
    before = _count(engine, "activities", u["on"]["id"])
    img = base64.b64decode(base64.b64encode(b"\x89PNG" + b"z" * 200))
    r = client.post("/api/track", headers=u["on"]["h"],
                    files={"file": ("s.png", img, "image/png")},
                    data={"timestamp": NOW.isoformat(), "app_name": SECRET})
    assert r.status_code in (404, 405)
    assert _count(engine, "activities", u["on"]["id"]) == before


@pytest.mark.parametrize("path,body", INGEST)
def test_anonymous_ingest_is_refused(client, path, body):
    assert client.post(path, json=body).status_code == 401


@pytest.mark.parametrize("path,body", INGEST)
def test_off_clock_ingest_stores_nothing(client, u, engine, path, body):
    before = {t: _count(engine, t, u["off"]["id"]) for t in TABLES}
    r = client.post(path, headers=u["off"]["h"], json=body)
    if path in ("/tracking/sync", "/tracking/heartbeat"):
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "not_clocked_in"
    else:
        assert r.status_code == 403, r.text
    assert {t: _count(engine, t, u["off"]["id"]) for t in TABLES} == before
    # An upsert would keep the row count; the payload must not land either.
    with engine.connect() as c:
        for table, col in (("live_statuses", "window_title"), ("app_sessions", "window_title"),
                           ("activities", "window_title"), ("browser_activities", "tab_title")):
            hit = c.execute(sa.text(f"SELECT COUNT(*) FROM {table} WHERE user_id = :u AND {col} = :s"),
                            {"u": u["off"]["id"], "s": SECRET}).scalar()
            assert hit == 0, (table, path)


def test_on_clock_heartbeat_and_screenshot_are_stored(client, u, engine):
    r = client.post("/tracking/heartbeat", headers=u["on"]["h"], json={"app_name": "Editor"})
    assert r.status_code == 200 and r.json()["clocked_in"] is True
    assert _count(engine, "live_statuses", u["on"]["id"]) == 1
    before = _count(engine, "activities", u["on"]["id"])
    r = client.post("/tracking/screenshot", headers=u["on"]["h"],
                    json={"image": "", "timestamp": NOW.isoformat()})
    assert r.status_code == 200, r.text
    assert _count(engine, "activities", u["on"]["id"]) == before + 1
