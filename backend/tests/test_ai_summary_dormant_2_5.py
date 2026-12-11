"""Task 2.5 (D7, R33): the AI summary is dormant.

No plan or contract grants ``ai.summary``, the projection hides it, and the
server refuses every ``/ai`` route with the commercial rollout off. Nothing in
the backend calls an external model.
"""
import itertools
import pathlib
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from app.commercial import manifests
from database import models
from database.database import Base

_ids = itertools.count(959500)
APP = pathlib.Path(__file__).resolve().parents[1] / "app"


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def worker(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name="AT-D7")); s.commit()
    u = models.User(name="d7", email=f"d7_{uuid.uuid4().hex}@x.com", password="x",
                    role="employee", is_active=True, organization_id=oid)
    s.add(u); s.commit()
    out = {"id": u.id, "h": {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}}
    s.close()
    return out


def test_no_plan_grants_it_and_the_projection_hides_it():
    assert "ai.summary" in manifests.DORMANT
    for plan in (*manifests.PLANS, manifests.INTERNAL_PLAN):
        assert manifests.decision_for(plan, "ai.summary") == manifests.DENY
    assert not manifests.is_upsellable("ai.summary")
    for worker_view in (True, False):
        assert manifests.presentation_for(manifests.DENY, "ai.summary",
                                          is_worker=worker_view) == manifests.HIDE


def test_the_routes_are_refused(client, worker, monkeypatch):
    monkeypatch.delenv("ENTITLEMENT_ENFORCEMENT", raising=False)
    for path in (f"/ai/summary/{worker['id']}", f"/ai/summary-weekly/{worker['id']}"):
        r = client.get(path, headers=worker["h"])
        assert r.status_code == 403, (path, r.text)
        assert r.json()["detail"]["feature"] == "ai.summary"


def test_no_external_model_call():
    pat = re.compile(r"api\.anthropic\.com|api\.openai\.com|generativelanguage|ANTHROPIC_API_KEY|OPENAI_API_KEY")
    hits = [str(p) for p in APP.rglob("*.py") if pat.search(p.read_text(encoding="utf-8"))]
    assert not hits, hits
