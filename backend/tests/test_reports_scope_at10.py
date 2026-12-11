"""AT10 for /reports (task 1.1, R10).

* ``/reports/break-governance`` read every tenant's users and breaks: it was
  the one report whose user query had no organization filter.
* No /reports route checked a role, so any employee could read organization-
  wide reports. Every route now requires admin or HR.
"""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from database import models

_ids = itertools.count(951000)


@pytest.fixture(scope="module")
def app(engine):
    import main
    from database.database import Base
    Base.metadata.create_all(engine)
    return main.app


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def orgs(app, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token

    s = sessionmaker(bind=engine)()
    now = datetime.now(timezone.utc)
    out = {}
    for tag in ("A", "B"):
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"AT10-RPT-ORG-{tag}"))
        s.add(models.OrgSettings(organization_id=oid, default_timezone="UTC"))
        s.commit()
        users = {}
        for role in ("admin", "hr", "manager", "employee"):
            u = models.User(name=f"AT10-RPT-{role.upper()}-{tag}",
                            email=f"at10rpt_{role}_{tag}_{uuid.uuid4().hex}@x.com",
                            password="x", role=role, is_active=True, organization_id=oid)
            s.add(u)
            s.commit()
            users[role] = u.id
        s.add(models.BreakSession(user_id=users["employee"], organization_id=oid,
                                  break_start=now - timedelta(hours=1),
                                  break_end=now - timedelta(minutes=45), break_seconds=900,
                                  is_active=False, status="ended",
                                  reason=f"AT10-RPT-BRK-{tag}"))
        s.commit()
        out[tag] = {"org": oid, **{f"{r}_id": i for r, i in users.items()},
                    **{r: {"Authorization": f"Bearer {create_access_token({'user_id': i})}"}
                       for r, i in users.items()}}
    s.close()
    return out


def test_break_governance_admin_sees_only_own_tenant(client, orgs):
    r = client.get("/reports/break-governance", headers=orgs["A"]["admin"])
    assert r.status_code == 200, r.text
    reasons = {row["reason"] for row in r.json()["rows"]}
    assert "AT10-RPT-BRK-A" in reasons            # positive control: the seed is in range
    assert "AT10-RPT-BRK-B" not in r.text, "tenant B's break reached tenant A"
    assert "AT10-RPT-EMPLOYEE-B" not in r.text


def test_break_governance_foreign_user_id_returns_nothing(client, orgs):
    r = client.get(f"/reports/break-governance?user_id={orgs['B']['employee_id']}",
                   headers=orgs["A"]["admin"])
    assert r.status_code == 200, r.text
    assert r.json()["rows"] == []
    assert "AT10-RPT-BRK-B" not in r.text


def test_break_governance_hr_allowed(client, orgs):
    r = client.get("/reports/break-governance", headers=orgs["B"]["hr"])
    assert r.status_code == 200, r.text
    assert {row["reason"] for row in r.json()["rows"]} == {"AT10-RPT-BRK-B"}


def _report_routes(app):
    routes = sorted({r.path for r in app.routes
                     if getattr(r, "path", "").startswith("/reports/")
                     and "GET" in getattr(r, "methods", set())})
    assert len(routes) >= 16, routes              # the scan really found the router (16 after task 2.2)
    return routes


@pytest.mark.parametrize("role", ["employee", "manager"])
def test_every_report_route_denies_non_admin_roles(client, app, orgs, role):
    allowed = [(p, r.status_code) for p in _report_routes(app)
               for r in [client.get(p, headers=orgs["A"][role])] if r.status_code != 403]
    assert allowed == [], f"{role} reached: {allowed}"


def test_every_report_route_requires_a_token(client, app):
    open_ = [(p, r.status_code) for p in _report_routes(app)
             for r in [client.get(p)] if r.status_code not in (401, 403)]
    assert open_ == []
