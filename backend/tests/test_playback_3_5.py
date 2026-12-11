"""Task 3.5 (R30; AT15): playback days and markers.

* `?date=` is the workspace's calendar day, not the UTC one.
* The list holds stills only; a row without an image is a gap the viewer marks.
* `/api/screenshots/deleted` says when deleted stills of a worker's day were
  taken, within the viewer's reviewer scope.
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

_ids = itertools.count(962000)
THUMB = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"z" * 300).decode()
# 01:30 on 11 Dec in Kolkata, still 10 Dec in UTC.
LATE = datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def w(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name=f"PB35-{oid}")); s.commit()
    s.add(models.OrgSettings(organization_id=oid, default_timezone="Asia/Kolkata")); s.commit()
    out = {"h": {}, "id": {}}
    for key, role in (("admin", "admin"), ("w1", "employee"), ("w2", "employee")):
        u = models.User(name=f"pb35 {key}", email=f"pb35_{key}_{uuid.uuid4().hex}@x.com",
                        password="x", role=role, is_active=True, organization_id=oid)
        s.add(u); s.commit()
        out["id"][key] = u.id
        out["h"][key] = {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}
    w1 = out["id"]["w1"]
    keep = models.Activity(user_id=w1, organization_id=oid, timestamp=LATE, thumbnail=THUMB)
    gone = models.Activity(user_id=w1, organization_id=oid, timestamp=LATE.replace(minute=10),
                           thumbnail=THUMB)
    blank = models.Activity(user_id=w1, organization_id=oid, timestamp=LATE.replace(minute=20))
    s.add_all([keep, gone, blank]); s.commit()
    out.update(keep=keep.id, gone=gone.id, blank=blank.id)
    s.close()
    return out


def _ids_on(client, w, day):
    r = client.get(f"/api/screenshots?user_id={w['id']['w1']}&date={day}", headers=w["h"]["admin"])
    assert r.status_code == 200, r.text
    return {row["id"] for row in r.json()}


def test_date_is_the_workspace_day_and_only_stills_are_listed(client, w):
    assert _ids_on(client, w, "2026-12-11") == {w["keep"], w["gone"]}
    assert _ids_on(client, w, "2026-12-10") == set()


def test_deleted_stills_are_marked_in_scope(client, w):
    r = client.delete(f"/api/screenshots/{w['gone']}", headers=w["h"]["admin"])
    assert r.status_code == 200, r.text
    assert _ids_on(client, w, "2026-12-11") == {w["keep"]}

    url = f"/api/screenshots/deleted?user_id={w['id']['w1']}&date=2026-12-11"
    [row] = client.get(url, headers=w["h"]["admin"]).json()
    assert row["id"] == w["gone"]
    assert datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")) == LATE.replace(minute=10)
    # The worker sees their own; another worker sees nothing.
    assert len(client.get(url, headers=w["h"]["w1"]).json()) == 1
    assert client.get(url, headers=w["h"]["w2"]).json() == []
    # Another day of the workspace has none.
    assert client.get(url.replace("2026-12-11", "2026-12-10"), headers=w["h"]["admin"]).json() == []
