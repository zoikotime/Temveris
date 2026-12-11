"""Task 2.2 (handoff X4): no activity scores, rankings or input-based risk flags.

* The per-sample productivity score has no column.
* The risk lists and the keystroke-ranked input report are gone.
* The day summary states figures; it does not rate the worker.
* The shown Active % is the real active/worked ratio: no floor, no jitter,
  no rank spread.
"""
from __future__ import annotations

import itertools
import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(959000)
NOW = datetime.now(timezone.utc)
GONE_ROUTES = re.compile(r"risk-users|/reports/input-activity|integrity-scores|compute-integrity")
RATING_WORDS = re.compile(r"productiv|distraction|excellent|reviewing workflow", re.I)


def test_no_score_column():
    assert "productivity_score" not in Base.metadata.tables["activities"].columns.keys()


def test_no_fraud_score_table():
    # The work-evidence integrity score rated sessions for "idle spoofing"
    # (active with zero input), break counts and gaps: an input-based fraud flag.
    assert "integrity_scores" not in Base.metadata.tables
    from app.wec import service
    assert not hasattr(service, "compute_integrity_score")


def test_the_routes_are_gone():
    import main
    assert [p for r in main.app.routes if GONE_ROUTES.search(p := getattr(r, "path", ""))] == []


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def admin_and_worker(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name="AT-X4")); s.commit()
    users = {}
    for role in ("admin", "employee"):
        u = models.User(name=f"x4-{role}", email=f"x4_{role}_{uuid.uuid4().hex}@x.com",
                        password="x", role=role, is_active=True, organization_id=oid)
        s.add(u); s.commit()
        users[role] = {"id": u.id,
                       "h": {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}}
    w = users["employee"]["id"]
    s.add(models.ClockSession(user_id=w, organization_id=oid, is_active=False,
                              clock_in_time=NOW - timedelta(hours=2),
                              clock_out_time=NOW - timedelta(minutes=1),
                              total_seconds=7200))
    # One idle sample in three: the summary must report figures, not a grade.
    for i, active in enumerate((True, True, False)):
        s.add(models.Activity(user_id=w, organization_id=oid, is_active=active,
                              key_presses=0, mouse_clicks=0,
                              timestamp=NOW - timedelta(minutes=30 + i)))
    # Input measurement is OFF by default (task 3.1); this workspace turned it on.
    s.add(models.AppSettings(organization_id=oid, key="track_keyboard", value="true",
                             team_key=None, user_id=None))
    s.commit()
    s.close()
    return users


def test_day_summary_states_figures_without_rating(client, admin_and_worker, monkeypatch):
    # The summary is dormant (task 2.5); switch it on the way Product would.
    from app.commercial import manifests
    monkeypatch.setattr(manifests, "SERVER_DENIED", manifests.GLOBALLY_DENIED)
    w = admin_and_worker["employee"]
    for path in (f"/ai/summary/{w['id']}", f"/ai/summary-weekly/{w['id']}"):
        r = client.get(path, headers=w["h"])
        assert r.status_code == 200, (path, r.text)
        assert not RATING_WORDS.search(r.text), (path, r.text)


def test_team_active_pct_is_the_plain_ratio(client, admin_and_worker):
    r = client.get("/employees/team", headers=admin_and_worker["admin"]["h"])
    assert r.status_code == 200, r.text
    rows = r.json()
    worker = next(x for x in rows if x["id"] == admin_and_worker["employee"]["id"])
    # A stopped worker with no engine windows: the old rank spread showed 82%.
    assert worker["status"] == "Stopped" and worker["worked_today_seconds"] > 0, worker
    for row in rows:
        assert "_sk" not in row
        worked, active = row["worked_today_seconds"], row["active_today_seconds"]
        expected = round(min(100.0 * active / worked, 95.0), 2) if worked else 0.0
        assert row["active_pct"] == expected, row
