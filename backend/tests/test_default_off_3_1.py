"""Task 3.1 (R7; handoff F14-F16 "Default OFF"): capture and input measurement
are off until a workspace turns them on, and an unmeasured worker has no Active %.
"""
import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.settings import scope
from app.settings.router import DEFAULTS, INPUT_DEFAULTS, input_measured
from database import models
from database.database import Base

_ids = itertools.count(959700)
NOW = datetime.now(timezone.utc)


def test_capture_and_input_default_off():
    assert DEFAULTS["screenshot_enabled"] == "false"
    assert DEFAULTS["track_keyboard"] == "false"
    assert DEFAULTS["track_mouse"] == "false"
    assert input_measured(INPUT_DEFAULTS) is False
    assert input_measured({"track_keyboard": "false", "track_mouse": "true"}) is True


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def org(client, engine):
    """One admin and three clocked-in workers: on defaults, team override, own override."""
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name="AT-3.1")); s.commit()
    out = {"oid": oid}
    for name, role, team in (("admin", "admin", None), ("plain", "employee", "ops"),
                             ("teamed", "employee", "sales"), ("own", "employee", "ops")):
        u = models.User(name=f"d31-{name}", email=f"d31_{name}_{uuid.uuid4().hex}@x.com",
                        password="x", role=role, is_active=True, organization_id=oid, team=team)
        s.add(u); s.commit()
        out[name] = {"id": u.id, "h": {"Authorization":
                                       f"Bearer {create_access_token({'user_id': u.id})}"}}
        if role == "employee":
            s.add(models.ClockSession(user_id=u.id, organization_id=oid, is_active=True,
                                      clock_in_time=NOW - timedelta(minutes=40)))
            s.add(models.Activity(user_id=u.id, organization_id=oid, is_active=False,
                                  key_presses=0, mouse_clicks=0,
                                  timestamp=NOW - timedelta(minutes=30)))
    s.add(models.AppSettings(organization_id=oid, key="track_mouse", value="true",
                             team_key="sales", user_id=None))
    s.add(models.AppSettings(organization_id=oid, key="track_keyboard", value="true",
                             team_key=None, user_id=out["own"]["id"]))
    s.commit()
    users = s.query(models.User).filter(models.User.organization_id == oid).all()
    out["batched"] = scope.resolve_effective_for_users(s, oid, users, INPUT_DEFAULTS)
    out["single"] = {u.id: scope.resolve_effective(s, u, INPUT_DEFAULTS) for u in users}
    s.close()
    return out


def test_batched_resolution_matches_the_per_user_cascade(org):
    assert org["batched"] == org["single"]


def test_team_status_labels_unmeasured_workers(client, org):
    r = client.get("/employees/team", headers=org["admin"]["h"])
    assert r.status_code == 200, r.text
    rows = {e["id"]: e for e in r.json()}
    plain = rows[org["plain"]["id"]]
    assert plain["input_measured"] is False
    assert plain["active_pct"] is None
    assert plain["is_idle_alert"] is False and plain["idle_now_seconds"] == 0
    for who in ("teamed", "own"):
        row = rows[org[who]["id"]]
        assert row["input_measured"] is True, who
        assert isinstance(row["active_pct"], (int, float)), who


def test_worker_views_carry_the_flag(client, org):
    h = org["plain"]["h"]
    past = (NOW - timedelta(days=1)).date().isoformat()   # never "future" in any timezone
    day = client.get(f"/employees/me/day-summary?date={past}", headers=h).json()
    assert day["input_measured"] is False and day["active_pct"] is None
    summary = client.get("/api/activity-log/summary?scope=self", headers=h).json()
    assert summary["input_measured"] is False
    own = client.get("/api/activity-log/summary?scope=self", headers=org["own"]["h"]).json()
    assert own["input_measured"] is True
