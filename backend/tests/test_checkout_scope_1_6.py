"""Task 1.6 (R21): commercial checkout takes the organization from the session;
mark-paid-stub is gone; no path creates an admin without an organization."""
from __future__ import annotations

import importlib
import itertools
import sys
import uuid

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from database import models
from database.database import Base

_ids = itertools.count(954000)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def t(client, engine):
    from app.auth.service import create_access_token
    from app.commercial.models import CommercialOrganization, CommercialWorkspace
    s = sessionmaker(bind=engine)()
    out = {}
    for tag in ("A", "B"):
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"CO16-{tag}")); s.commit()
        admin = models.User(name=f"co16 {tag}", email=f"co16_{tag}_{uuid.uuid4().hex}@x.com",
                            password="x", role="admin", is_active=True, organization_id=oid)
        s.add(admin); s.commit()
        cid = f"org_co16{tag}{uuid.uuid4().hex[:8]}"
        s.add(CommercialOrganization(id=cid, name=f"CO16 {tag}", operational_org_id=oid,
                                     owner_user_id=admin.id)); s.commit()
        wid = f"wsp_co16{tag}{uuid.uuid4().hex[:8]}"
        s.add(CommercialWorkspace(id=wid, organization_id=cid, slug=wid, name=f"ws {tag}")); s.commit()
        out[tag] = {"corg": cid, "ws": wid,
                    "h": {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}}
    s.close()
    return out


QUOTE = {"plan": "verified", "billing_cycle": "monthly", "seat_count": 2, "currency": "USD"}


def test_mark_paid_stub_is_gone(client, t):
    import main
    assert [r.path for r in main.app.routes if "mark-paid-stub" in getattr(r, "path", "")] == []
    r = client.post("/api/v1/billing/checkout-session/chk_x/mark-paid-stub", headers=t["A"]["h"])
    assert r.status_code in (404, 405)


def test_quote_uses_the_callers_organization(client, t, engine):
    r = client.post("/api/v1/billing/quote", headers=t["A"]["h"], json=QUOTE)
    assert r.status_code == 200, r.text
    qid = r.json().get("quote_id") or r.json().get("id")
    with engine.connect() as c:
        org = c.execute(sa.text("SELECT organization_id FROM commercial_price_quotes WHERE id = :q"),
                        {"q": qid}).scalar()
    assert org == t["A"]["corg"]


@pytest.mark.parametrize("field", ["organization_id", "workspace_id"])
def test_quote_naming_another_tenant_is_refused(client, t, field):
    body = dict(QUOTE, **{field: t["B"]["corg" if field == "organization_id" else "ws"]})
    r = client.post("/api/v1/billing/quote", headers=t["A"]["h"], json=body)
    assert r.status_code == 403, r.text


def test_another_tenants_quote_is_not_readable(client, t, engine):
    r = client.post("/api/v1/billing/quote", headers=t["B"]["h"], json=QUOTE)
    assert r.status_code == 200, r.text
    body = r.json()
    qid = body.get("quote_id") or body.get("id")
    with engine.connect() as c:
        org_of_quote = c.execute(sa.text("SELECT organization_id FROM commercial_price_quotes WHERE id = :q"),
                                 {"q": qid}).scalar()
    assert org_of_quote == t["B"]["corg"]
    assert client.get(f"/api/v1/billing/quote/{qid}", headers=t["B"]["h"]).status_code == 200
    assert client.get(f"/api/v1/billing/quote/{qid}", headers=t["A"]["h"]).status_code == 404


@pytest.mark.parametrize("field", ["organization_id", "workspace_id"])
def test_checkout_naming_another_tenant_is_refused(client, t, field):
    body = dict(QUOTE, **{field: t["B"]["corg" if field == "organization_id" else "ws"]})
    r = client.post("/api/v1/billing/checkout-session", headers=t["A"]["h"], json=body)
    assert r.status_code == 403, r.text


def test_checkout_without_an_organization_in_the_body_uses_the_session(client, t, engine):
    r = client.post("/api/v1/billing/checkout-session", headers=t["A"]["h"], json=QUOTE)
    assert r.status_code == 200, r.text
    sid = r.json()["checkout_session_id"]
    with engine.connect() as c:
        org = c.execute(sa.text("SELECT organization_id FROM commercial_checkout_sessions WHERE id = :s"),
                        {"s": sid}).scalar()
    assert org == t["A"]["corg"]


def _create_admin_module(monkeypatch):
    """Import create_admin without loading backend/.env into the test process."""
    import dotenv
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    sys.modules.pop("create_admin", None)
    return importlib.import_module("create_admin")


def _empty_users_db():
    eng = sa.create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng, tables=[models.Organization.__table__, models.User.__table__])
    return sessionmaker(bind=eng)()


def test_create_admin_refuses_a_tenant_admin_without_an_organization(monkeypatch):
    ca = _create_admin_module(monkeypatch)
    db = _empty_users_db()
    with pytest.raises(SystemExit):
        ca.create_tenant_admin(db)
    assert db.query(models.User).count() == 0


def test_create_admin_platform_account_holds_no_tenant_role(monkeypatch):
    ca = _create_admin_module(monkeypatch)
    monkeypatch.setattr(ca, "_password", lambda env_name: "pw-for-test")
    db = _empty_users_db()
    ca.create_super_admin(db)
    u = db.query(models.User).one()
    assert u.organization_id is None and u.role == "employee"
