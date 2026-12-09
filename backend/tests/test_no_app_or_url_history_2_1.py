"""Task 2.1 (AT02; handoff X1-X3, X5): no window titles, application names,
URL/tab history or app/site productivity classification, anywhere.

* No table or column exists to hold them.
* An old desktop client that still sends them is accepted, and the values
  are stored nowhere.
* The routes that served or classified them are gone.
"""
from __future__ import annotations

import itertools
import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(958000)
SECRET = "SECRET-AT02-VALUE"
NOW = datetime.now(timezone.utc)

GONE_TABLES = {"browser_activities", "app_sessions", "domain_categories", "app_categories",
               "focus_sessions", "workflow_transitions", "daily_intelligence_summaries"}
GONE_COLUMNS = {"app_name", "window_title", "tab_title", "favicon_url", "app_engagement_score"}
GONE_ROUTES = re.compile(
    r"^/browser|app-review|app-history|app-analytics|productivity-insights|apps-sites"
    r"|^/api/activities$|/intelligence/(workflows|focus-sessions|context-switches|daily-summary|materialise)")


def test_no_table_or_column_can_hold_it():
    assert GONE_TABLES.isdisjoint(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        assert GONE_COLUMNS.isdisjoint(table.columns.keys()), name


def test_the_routes_are_gone():
    import main
    assert [p for r in main.app.routes if GONE_ROUTES.search(p := getattr(r, "path", ""))] == []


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
    s.add(models.Organization(id=oid, name="AT02")); s.commit()
    w = models.User(name="at02", email=f"at02_{uuid.uuid4().hex}@x.com", password="x",
                    role="employee", is_active=True, organization_id=oid)
    s.add(w); s.commit()
    s.add(models.ClockSession(user_id=w.id, organization_id=oid, is_active=True,
                              clock_in_time=NOW - timedelta(hours=1)))
    s.commit()
    out = {"id": w.id, "h": {"Authorization": f"Bearer {create_access_token({'user_id': w.id})}"}}
    s.close()
    return out


def test_an_old_client_payload_is_stored_nowhere(client, worker, engine):
    old = {"app_name": SECRET, "window_title": SECRET, "url": f"https://x.test/{SECRET}",
           "domain": SECRET, "tab_title": SECRET}
    for path, body in (("/tracking/heartbeat", old), ("/tracking/sync", old),
                       ("/tracking/screenshot", {**old, "image": "", "timestamp": NOW.isoformat()})):
        r = client.post(path, headers=worker["h"], json=body)
        assert r.status_code == 200, (path, r.text)
        assert SECRET not in r.text, path

    # Scan every text-bearing column of every table for the value.
    with engine.connect() as c:
        for table in Base.metadata.sorted_tables:
            cols = [col.name for col in table.columns
                    if isinstance(col.type, (sa.String, sa.Text, sa.JSON))]
            if not cols:
                continue
            where = " OR ".join(f'CAST("{col}" AS TEXT) LIKE :s' for col in cols)
            hit = c.execute(sa.text(f'SELECT COUNT(*) FROM "{table.name}" WHERE {where}'),
                            {"s": f"%{SECRET}%"}).scalar()
            assert hit == 0, table.name
