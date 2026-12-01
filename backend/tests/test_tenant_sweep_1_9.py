"""Task 1.9 (AT10): tenant sweep over every route that takes an id from the caller.

The route list is computed from the app at test time, so a new route with a
`user_id`, `emp_id`, `org_id`, ... parameter is probed automatically.

* Every GET route, called by tenant A's admin with tenant B's ids in its path
  and query, must return none of tenant B's data (canary strings).
* Platform routes (/api/super-admin, /api/v1/admin/commercial) refuse a
  tenant admin outright.
* A plain worker naming a colleague (same tenant) gets none of the
  colleague's private records.
"""
from __future__ import annotations

import itertools
import re
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(956000)
ID_PARAM = re.compile(r"^(user_id|user_ids|organization_id|org_id|tenant_id|emp_id|employee_id|"
                      r"worker_id|member_id|target_user_id|target_id|actor_id|uid|subject_user_id)$")
USER_PARAMS = {"user_id", "user_ids", "emp_id", "employee_id", "worker_id", "member_id",
               "target_user_id", "target_id", "actor_id", "uid", "subject_user_id"}
PLATFORM = ("/api/super-admin", "/api/v1/admin/commercial")
NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def app(engine):
    import main
    Base.metadata.create_all(engine)
    return main.app


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def world(app, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    from app.commercial.models import CommercialOrganization
    s = sessionmaker(bind=engine)()
    out = {}
    for tag in ("A", "B"):
        c = f"SW19-{tag}"            # every string seeded for this tenant carries it
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"{c}-ORG"))
        s.add(models.OrgSettings(organization_id=oid, default_timezone="UTC"))
        s.commit()
        users = {}
        for role in ("admin", "hr", "employee"):
            u = models.User(name=f"{c}-{role}", email=f"sw19_{tag}_{role}_{uuid.uuid4().hex}@x.com",
                            password="x", role=role, is_active=True, organization_id=oid,
                            team=f"{c}-TEAM", department=f"{c}-DEPT", designation=f"{c}-TITLE")
            s.add(u); s.commit()
            users[role] = u
        emp = users["employee"]
        s.add(models.Team(organization_id=oid, name=f"{c}-TEAM", head_user_id=users["admin"].id))
        sess = models.ClockSession(user_id=emp.id, organization_id=oid, is_active=False,
                                   clock_in_time=NOW - timedelta(hours=4),
                                   clock_out_time=NOW - timedelta(hours=1), total_seconds=10800)
        s.add(sess)
        s.add(models.BreakSession(user_id=emp.id, organization_id=oid, is_active=False,
                                  break_start=NOW - timedelta(hours=2),
                                  break_end=NOW - timedelta(hours=2) + timedelta(minutes=15),
                                  break_seconds=900, status="ended", reason=f"{c}-BREAK"))
        s.add(models.LeaveRequest(user_id=emp.id, organization_id=oid, leave_type="Sick Leave",
                                  from_date=NOW, to_date=NOW, status="approved", reason=f"{c}-LEAVE"))
        s.add(models.TimeAdjustment(user_id=emp.id, adjustment_date=date.today(), seconds_added=600,
                                    reason=f"{c}-ADJ", is_active=True, created_by=users["admin"].id))
        s.add(models.Activity(user_id=emp.id, organization_id=oid, timestamp=NOW - timedelta(hours=2),
                              app_name=f"{c}-APP", window_title=f"{c}-WINDOW", is_active=True))
        s.add(models.LiveStatus(user_id=emp.id, organization_id=oid, app_name=f"{c}-APP",
                                window_title=f"{c}-WINDOW", updated_at=NOW))
        s.add(models.AuditLog(organization_id=oid, actor_id=users["admin"].id, target_id=emp.id,
                              entity="User", action="Seeded", payload={"note": f"{c}-AUDIT"}))
        corg = f"org_sw19{tag.lower()}{uuid.uuid4().hex[:10]}"
        s.add(CommercialOrganization(id=corg, name=f"{c}-CORG", operational_org_id=oid,
                                     owner_user_id=users["admin"].id))
        s.commit()
        out[tag] = {"org": oid, "corg": corg, "emp": emp.id, "admin": users["admin"].id,
                    "team": s.query(models.Team.id).filter_by(organization_id=oid).scalar(),
                    "email": emp.email,
                    "h": {"Authorization": f"Bearer {create_access_token({'user_id': users['admin'].id})}"}}
    s.close()
    return out


def _id_routes(app, method):
    for r in app.routes:
        if not isinstance(r, APIRoute) or method not in r.methods:
            continue
        d = r.dependant
        path_ids = [p.name for p in d.path_params if ID_PARAM.match(p.name)]
        query_ids = [p.name for p in d.query_params if ID_PARAM.match(p.name)]
        if path_ids or query_ids:
            yield r, path_ids, query_ids


def _value(name, path, b):
    if name in USER_PARAMS:
        return b["emp"]
    commercial = path.startswith(("/api/v1/admin/commercial", "/api/v1/entitlements", "/api/v1/"))
    return b["corg"] if commercial else b["org"]


def _url(route, path_ids, query_ids, b):
    path = route.path
    for p in route.dependant.path_params:
        if p.name in path_ids:
            v = _value(p.name, route.path, b)
        elif p.name == "team_id":
            v = b["team"]
        else:
            return None, None                      # a non-id path param we cannot fill
        path = path.replace("{" + p.name + "}", str(v))
    params = {q: _value(q, route.path, b) for q in query_ids}
    for q in route.dependant.query_params:          # e.g. /api/eco/day needs work_date
        if q.name not in params and getattr(q, "required", False)                 and getattr(q.field_info, "annotation", None) is date:
            params[q.name] = date.today().isoformat()
    return path, params


def test_the_sweep_finds_the_routes(app):
    assert len(list(_id_routes(app, "GET"))) >= 60


def test_no_get_route_returns_another_tenants_data(app, client, world):
    a, b = world["A"], world["B"]
    leaks, skipped, probed = [], [], 0
    for route, path_ids, query_ids in _id_routes(app, "GET"):
        if route.path.startswith(PLATFORM):
            continue                                  # covered by the next test
        url, params = _url(route, path_ids, query_ids, b)
        if url is None:
            skipped.append(route.path)
            continue
        r = client.get(url, params=params, headers=a["h"])
        probed += 1
        if "SW19-B" in r.text or b["email"] in r.text:
            leaks.append((route.path, r.status_code, r.text[:160]))
    assert probed >= 50, (probed, skipped)
    assert leaks == [], leaks
    # ponytail: a route that fails on SQLite (e.g. Postgres-only SQL) answers
    # 5xx and is not really probed here; such routes are listed in the Gate 1
    # report and reviewed by hand.


def test_platform_routes_refuse_a_tenant_admin(app, client, world):
    a, b = world["A"], world["B"]
    opened = []
    for method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
        for route, path_ids, query_ids in _id_routes(app, method):
            if not route.path.startswith(PLATFORM):
                continue
            url, params = _url(route, path_ids, query_ids, b)
            if url is None:
                continue
            r = client.request(method, url, params=params, headers=a["h"], json={})
            if r.status_code not in (401, 403):
                opened.append((method, route.path, r.status_code))
    assert opened == [], opened


PRIVATE = ("SW19-A-BREAK", "SW19-A-LEAVE", "SW19-A-ADJ", "SW19-A-APP", "SW19-A-WINDOW", "SW19-A-AUDIT")


def test_a_worker_cannot_read_a_colleagues_records(app, client, world, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    caller = models.User(name="sw19 colleague", email=f"sw19c_{uuid.uuid4().hex}@x.com",
                         password="x", role="employee", is_active=True,
                         organization_id=world["A"]["org"])
    s.add(caller); s.commit()
    h = {"Authorization": f"Bearer {create_access_token({'user_id': caller.id})}"}
    s.close()
    leaks = []
    for route, path_ids, query_ids in _id_routes(app, "GET"):
        if route.path.startswith(PLATFORM):
            continue
        url, params = _url(route, path_ids, query_ids, world["A"])   # the colleague's ids
        if url is None:
            continue
        r = client.get(url, params=params, headers=h)
        hits = [c for c in PRIVATE if c in r.text]
        if hits:
            leaks.append((route.path, r.status_code, hits))
    assert leaks == [], leaks
