"""Task 1.5 (R6): who may list, view and delete screenshots, and the audit trail.

* Worker: own screenshots only.
* Manager: own, plus workers whose User.team names a team (same organization)
  the manager heads; trimmed, case-insensitive.
* Admin and HR: every worker in their organization. Only admin may delete.
* Every list, image view and delete writes an AuditLog row.
* Only admin/HR may change User.team (PUT /employees/{id}).
"""
from __future__ import annotations

import base64
import itertools
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(953000)
THUMB = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"y" * 300).decode()


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def w(client, engine):
    """Org A: admin, hr, managers m1 (heads "Ops") and m2 (heads "Sales"),
    workers w1 (" ops "), w2 ("Sales"), w3 ("Opsx"). Org B: a team also
    called "Ops" and its worker wb."""
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    out = {"shot": {}, "h": {}, "id": {}}

    def org(tag):
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"SS15-{tag}")); s.commit()
        return oid

    def user(key, oid, role, team=None):
        u = models.User(name=f"ss15 {key}", email=f"ss15_{key}_{uuid.uuid4().hex}@x.com",
                        password="x", role=role, is_active=True, organization_id=oid, team=team)
        s.add(u); s.commit()
        out["id"][key] = u.id
        out["h"][key] = {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}
        return u

    def shot(key, oid):
        a = models.Activity(user_id=out["id"][key], organization_id=oid, app_name="x",
                            timestamp=datetime.now(timezone.utc), thumbnail=THUMB)
        s.add(a); s.commit()
        out["shot"][key] = a.id

    a, b = org("A"), org("B")
    out["org_a"] = a
    user("admin", a, "admin"); user("hr", a, "hr")
    m1 = user("m1", a, "manager"); m2 = user("m2", a, "manager")
    user("w1", a, "employee", " ops "); user("w2", a, "employee", "Sales")
    user("w3", a, "employee", "Opsx")
    s.add_all([models.Team(organization_id=a, name="Ops", head_user_id=m1.id),
               models.Team(organization_id=a, name="Sales", head_user_id=m2.id)])
    bh = user("bhead", b, "manager")
    user("wb", b, "employee", "Ops")
    s.add(models.Team(organization_id=b, name="Ops", head_user_id=bh.id)); s.commit()
    for k in ("w1", "w2", "w3", "m1"):
        shot(k, a)
    shot("wb", b)
    s.close()
    return out


def _listed(client, w, who, **params):
    r = client.get("/api/screenshots", headers=w["h"][who], params=params)
    assert r.status_code == 200, r.text
    return {row["id"] for row in r.json()}


def _img(client, w, who, target):
    return client.get(f"/api/screenshots/{w['shot'][target]}/image", headers=w["h"][who]).status_code


def test_worker_sees_only_own(client, w):
    assert _listed(client, w, "w1") == {w["shot"]["w1"]}
    assert _listed(client, w, "w1", user_id=w["id"]["w2"]) == set()
    assert _img(client, w, "w1", "w1") == 200
    assert _img(client, w, "w1", "w2") == 404


def test_manager_sees_own_and_headed_team_trimmed_case_insensitive(client, w):
    assert _listed(client, w, "m1") == {w["shot"]["m1"], w["shot"]["w1"]}
    assert _img(client, w, "m1", "w1") == 200
    assert _img(client, w, "m1", "w2") == 404      # another manager's team
    assert _img(client, w, "m1", "w3") == 404      # "Opsx" is not "Ops"
    assert _img(client, w, "m1", "wb") == 404      # same team name, other tenant
    assert _listed(client, w, "m2") == {w["shot"]["w2"]}


def test_hr_and_admin_see_the_whole_organization(client, w):
    org_a = {w["shot"][k] for k in ("w1", "w2", "w3", "m1")}
    assert org_a <= _listed(client, w, "hr")
    assert org_a <= _listed(client, w, "admin")
    assert w["shot"]["wb"] not in _listed(client, w, "admin")


def test_mine_is_the_callers_own_even_for_admin(client, w):
    r = client.get("/api/screenshots/mine", headers=w["h"]["admin"])
    assert r.status_code == 200 and r.json() == []
    r = client.get("/api/screenshots/mine", headers=w["h"]["w1"])
    assert {row["id"] for row in r.json()} == {w["shot"]["w1"]}


def _audit_rows(engine, action, actor_id):
    from sqlalchemy.orm import sessionmaker
    s = sessionmaker(bind=engine)()
    try:
        return s.query(models.AuditLog).filter_by(entity="Screenshot", action=action,
                                                   actor_id=actor_id).all()
    finally:
        s.close()


def test_views_and_lists_are_audited(client, w, engine):
    before = len(_audit_rows(engine, "ScreenshotViewed", w["id"]["m1"]))
    assert _img(client, w, "m1", "w1") == 200
    rows = _audit_rows(engine, "ScreenshotViewed", w["id"]["m1"])
    assert len(rows) == before + 1
    assert rows[-1].target_id == w["shot"]["w1"] and rows[-1].payload["user_id"] == w["id"]["w1"]
    assert rows[-1].organization_id == w["org_a"]
    n = len(_audit_rows(engine, "ScreenshotListViewed", w["id"]["hr"]))
    _listed(client, w, "hr")
    assert len(_audit_rows(engine, "ScreenshotListViewed", w["id"]["hr"])) == n + 1


def test_denied_view_is_not_served_and_not_logged_as_viewed(client, w, engine):
    before = len(_audit_rows(engine, "ScreenshotViewed", w["id"]["w1"]))
    assert _img(client, w, "w1", "w2") == 404
    assert len(_audit_rows(engine, "ScreenshotViewed", w["id"]["w1"])) == before


@pytest.mark.parametrize("who", ["w1", "m1", "hr"])
def test_only_admin_may_delete(client, w, who):
    r = client.delete(f"/api/screenshots/{w['shot']['w1']}", headers=w["h"][who])
    assert r.status_code == 403
    assert _img(client, w, "admin", "w1") == 200


def test_admin_delete_is_audited(client, w, engine):
    r = client.delete(f"/api/screenshots/{w['shot']['w3']}", headers=w["h"]["admin"])
    assert r.status_code == 200, r.text
    assert _img(client, w, "admin", "w3") == 404
    rows = [r for r in _audit_rows(engine, "ScreenshotDeleted", w["id"]["admin"])
            if r.target_id == w["shot"]["w3"]]
    assert len(rows) == 1 and rows[0].payload["user_id"] == w["id"]["w3"]


def test_no_bulk_download_or_export_route():
    import main
    paths = [getattr(r, "path", "") for r in main.app.routes]
    assert [p for p in paths if p.startswith("/api/screenshots")
            and any(k in p for k in ("download", "export", "zip", "bulk"))] == []


def test_worker_cannot_change_any_team(client, w, engine):
    for target in ("w1", "w2"):
        r = client.put(f"/employees/{w['id'][target]}", headers=w["h"]["w1"], json={"team": "Sales"})
        assert r.status_code == 403, (target, r.text)
    assert _listed(client, w, "m2") == {w["shot"]["w2"]}   # w1 did not join Sales


def test_hr_can_change_a_team(client, w):
    r = client.put(f"/employees/{w['id']['w2']}", headers=w["h"]["hr"], json={"team": "ops"})
    assert r.status_code == 200, r.text
    try:
        assert w["shot"]["w2"] in _listed(client, w, "m1")
    finally:
        client.put(f"/employees/{w['id']['w2']}", headers=w["h"]["hr"], json={"team": "Sales"})
