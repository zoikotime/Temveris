"""Task 1.2 (R9, D10, X7): the proof-of-work module is gone.

Its routes stored GPS coordinates and served any tenant's records by user id.
Old-client payloads and direct API calls must now reach nothing and store
nothing.
"""
from __future__ import annotations

import importlib.util
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from database import models
from database.database import Base


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def admin_headers(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    org = models.Organization(name="POW-REMOVED-ORG")
    s.add(org); s.commit()
    u = models.User(name="pow admin", email=f"pow_{uuid.uuid4().hex}@x.com", password="x",
                    role="admin", is_active=True, organization_id=org.id)
    s.add(u); s.commit()
    h = {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}
    s.close()
    return h


def test_module_is_deleted():
    assert importlib.util.find_spec("app.proof_of_work") is None


def test_no_route_under_pow():
    import main
    assert [r.path for r in main.app.routes if getattr(r, "path", "").startswith("/pow")] == []


def test_tables_are_not_in_the_model():
    assert "work_records" not in Base.metadata.tables
    assert "fraud_events" not in Base.metadata.tables
    assert not hasattr(models, "WorkRecord") and not hasattr(models, "FraudEvent")


def _no_api_answered(r):
    """404/405, or the SPA catch-all (main.py serve_spa), which answers every
    unknown GET with the app shell or {"detail": "Not Found"}."""
    if r.status_code in (404, 405):
        return True
    return r.status_code == 200 and (
        r.headers.get("content-type", "").startswith("text/html")
        or r.json() == {"detail": "Not Found"})


@pytest.mark.parametrize("method,path,body", [
    ("post", "/pow/records", {"timestamp": "2026-11-30T10:00:00Z", "duration": 600,
                              "latitude": 51.5, "longitude": -0.12, "device_id": "old-client"}),
    ("get", "/pow/records/user/1", None),
    ("get", "/pow/records/abc", None),
    ("post", "/pow/records/abc/validate", None),
    ("get", "/pow/dashboard", None),
    ("get", "/pow/fraud-events", None),
    ("get", "/pow/admin/alerts", None),
    ("get", "/pow/admin/summary", None),
])
def test_old_calls_reach_nothing_and_store_nothing(client, admin_headers, engine, method, path, body):
    r = client.request(method.upper(), path, headers=admin_headers, json=body)
    assert _no_api_answered(r), (path, r.status_code, r.text[:200])
    assert "work_records" not in inspect(engine).get_table_names()
    assert "fraud_events" not in inspect(engine).get_table_names()
