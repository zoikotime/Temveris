"""Task 3.2 (R15): the worker's notice states the worker's real settings.

No hard-coded "on", frequency, blur or retention; no row for location, which
Temveris never collects.
"""
import itertools
import uuid

import pytest
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(959800)


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def workers(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    oid = next(_ids)
    s.add(models.Organization(id=oid, name="AT-3.2")); s.commit()
    out = {}
    for name in ("plain", "watched"):
        u = models.User(name=f"n32-{name}", email=f"n32_{name}_{uuid.uuid4().hex}@x.com",
                        password="x", role="employee", is_active=True, organization_id=oid)
        s.add(u); s.commit()
        out[name] = {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}
        if name == "watched":
            for k, v in (("screenshot_enabled", "true"), ("screenshot_interval", "900"),
                         ("screenshot_blur", "true"), ("track_keyboard", "true")):
                s.add(models.AppSettings(organization_id=oid, key=k, value=v,
                                         team_key=None, user_id=u.id))
    s.add(models.AppSettings(organization_id=oid, key="retention.screenshot_days",
                             value="45", team_key=None, user_id=None))
    s.commit(); s.close()
    return out


def _rows(client, h):
    r = client.get("/my-data/capture-config", headers=h)
    assert r.status_code == 200, r.text
    return {c["key"]: c for c in r.json()["captures"]}


def test_defaults_read_off_and_location_is_not_claimed(client, workers):
    rows = _rows(client, workers["plain"])
    assert set(rows) == {"time_tracking", "screenshots", "keyboard", "mouse"}
    assert rows["screenshots"]["state"] == "off" and rows["screenshots"]["meta"] == []
    assert rows["keyboard"]["state"] == "off" and rows["mouse"]["state"] == "off"


def test_the_notice_follows_the_workers_effective_settings(client, workers):
    rows = _rows(client, workers["watched"])
    shots = rows["screenshots"]
    assert shots["state"] == "on"
    assert "every 15 minutes" in shots["detail"]
    assert "Blur: on" in shots["meta"]
    assert shots["retention_label"] == "45 days, longer only under a legal hold"
    assert shots["retention_days"] == 45
    assert rows["keyboard"]["state"] == "activity_only"
    # Counts are not purged with the images (3.7), so the notice does not say they are.
    assert rows["keyboard"]["retention_label"] == "Kept with your work records"
    assert rows["mouse"]["state"] == "off"
