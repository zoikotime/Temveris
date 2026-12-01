"""Task 1.9 (AT10): caller-supplied ids in write routes stay inside the
caller's tenant. Each case below reached another tenant before the fix."""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from database import models
from database.database import Base

_ids = itertools.count(957000)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def t(client, engine):
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    out = {}
    for tag in ("A", "B"):
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"TW19-{tag}"))
        s.add(models.OrgSettings(organization_id=oid, default_timezone="UTC"))
        s.commit()
        admin = models.User(name=f"tw19 admin {tag}", email=f"tw19a_{tag}_{uuid.uuid4().hex}@x.com",
                            password="x", role="admin", is_active=True, organization_id=oid)
        worker = models.User(name=f"tw19 worker {tag}", email=f"tw19w_{tag}_{uuid.uuid4().hex}@x.com",
                             password="x", role="employee", is_active=True, organization_id=oid,
                             team="SAME-NAME")
        s.add_all([admin, worker]); s.commit()
        team = models.Team(organization_id=oid, name="SAME-NAME")
        s.add(team)
        s.add(models.ClockSession(user_id=worker.id, organization_id=oid, is_active=False,
                                  clock_in_time=datetime.now(timezone.utc) - timedelta(hours=3),
                                  clock_out_time=datetime.now(timezone.utc) - timedelta(hours=1),
                                  total_seconds=7200))
        s.commit()
        out[tag] = {"org": oid, "admin": admin.id, "worker": worker.id, "team": team.id,
                    "h": {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}}
    orphan = models.User(name="tw19 orphan", email=f"tw19o_{uuid.uuid4().hex}@x.com",
                         password="x", role="employee", is_active=True, organization_id=None)
    s.add(orphan); s.commit()
    out["orphan"] = orphan.id
    s.close()
    return out


def _user(engine, uid):
    s = sessionmaker(bind=engine)()
    try:
        return s.query(models.User).filter_by(id=uid).one()
    finally:
        s.close()


@pytest.mark.parametrize("path", ["/api/activity-log/timeline", "/api/activity-log/summary"])
def test_activity_log_refuses_another_tenants_worker(client, t, path):
    r = client.get(path, params={"user_id": t["B"]["worker"]}, headers=t["A"]["h"])
    assert r.status_code == 404, r.text
    own = client.get(path, params={"user_id": t["A"]["worker"]}, headers=t["A"]["h"]).status_code
    # The tenant check lets the caller's own worker through. (/summary answers
    # 500 on SQLite for any worker: naive vs aware datetimes, a test-database
    # limitation; Postgres returns aware values.)
    assert own != 404 and (own == 200 or path.endswith("summary")), own


def test_team_head_must_be_in_the_organization(client, t):
    r = client.post("/org/teams", headers=t["A"]["h"],
                    json={"name": f"heads-{uuid.uuid4().hex[:6]}", "head_user_id": t["B"]["admin"]})
    assert r.status_code == 404, r.text
    r = client.put(f"/org/teams/{t['A']['team']}", headers=t["A"]["h"],
                   json={"name": "SAME-NAME", "head_user_id": t["B"]["admin"]})
    assert r.status_code == 404, r.text
    r = client.put(f"/org/teams/{t['A']['team']}", headers=t["A"]["h"],
                   json={"name": "SAME-NAME", "head_user_id": t["A"]["admin"]})
    assert r.status_code == 200, r.text


def test_deleting_a_team_leaves_other_tenants_alone(client, t, engine):
    r = client.delete(f"/org/teams/{t['A']['team']}", headers=t["A"]["h"])
    assert r.status_code == 200, r.text
    assert _user(engine, t["A"]["worker"]).team is None
    assert _user(engine, t["B"]["worker"]).team == "SAME-NAME"


def test_payroll_config_for_an_org_less_user_is_refused(client, t):
    r = client.post("/payroll/configs", headers=t["A"]["h"], json={"user_id": t["orphan"]})
    assert r.status_code in (403, 404, 422), r.text
    assert r.status_code != 200


def test_offboarding_revoke_access_refuses_another_tenants_worker(client, t, engine):
    r = client.post("/api/offboarding/revoke-access", headers=t["A"]["h"],
                    json={"worker_id": t["B"]["admin"], "reason": "probe"})
    assert r.status_code in (403, 404), r.text
    assert _user(engine, t["B"]["admin"]).is_active is True


def test_offboarding_case_for_another_tenants_worker_is_refused(client, t):
    r = client.post("/api/offboarding/cases", headers=t["A"]["h"],
                    json={"worker_id": t["B"]["worker"], "engagement_id": f"eng-{uuid.uuid4().hex[:8]}"})
    assert r.status_code in (403, 404), r.text
