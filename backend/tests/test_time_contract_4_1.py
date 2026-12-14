"""Task 4.1 (R20, R27; AT03/AT04): the time contract at clock-in and clock-out.

* The database allows one open session per worker, whatever the code does.
* A clock-in records the workspace zone, the local work date and the device's
  own time; a malformed device time is ignored, never trusted.
* A retried clock-in or clock-out (same Idempotency-Key) returns the first
  result and changes nothing; a new request while clocked in is refused.
"""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from database import models
from database.database import Base

_ids = itertools.count(965000)
DEVICE = "2026-12-14T03:00:05+00:00"


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def db(engine):
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def _worker(db):
    from app.auth.service import create_access_token
    oid = next(_ids)
    db.add(models.Organization(id=oid, name=f"TC41-{oid}"))
    w = models.User(name="tc41", email=f"tc41_{uuid.uuid4().hex}@x.com", password="x",
                    role="employee", is_active=True, organization_id=oid)
    db.add(w); db.commit()
    return w.id, {"Authorization": f"Bearer {create_access_token({'user_id': w.id})}",
                  "X-Client-Type": "desktop"}


def _sessions(db, uid):
    db.expire_all()
    return db.query(models.ClockSession).filter_by(user_id=uid).all()


def test_the_database_refuses_a_second_open_session(db):
    uid, _ = _worker(db)
    now = datetime.now(timezone.utc)
    db.add(models.ClockSession(user_id=uid, clock_in_time=now))
    db.commit()
    db.add(models.ClockSession(user_id=uid, clock_in_time=now + timedelta(seconds=1)))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    # A closed session beside the open one is fine.
    db.add(models.ClockSession(user_id=uid, clock_in_time=now - timedelta(hours=9),
                               clock_out_time=now - timedelta(hours=1)))
    db.commit()


def test_clock_in_records_zone_local_date_and_device_time(client, db):
    uid, h = _worker(db)
    r = client.post("/employees/clock-in", headers={**h, "Idempotency-Key": "in-1", "X-Device-Time": DEVICE})
    assert r.json()["success"] is True, r.text
    [s] = _sessions(db, uid)
    assert s.time_zone and s.local_date is not None
    assert s.device_clock_in_at.replace(tzinfo=timezone.utc) == datetime.fromisoformat(DEVICE)
    assert s.clock_in_key == "in-1"


def test_a_bad_device_time_is_ignored(client, db):
    uid, h = _worker(db)
    assert client.post("/employees/clock-in", headers={**h, "X-Device-Time": "yesterday"}).json()["success"]
    assert _sessions(db, uid)[0].device_clock_in_at is None


def test_a_retried_clock_in_returns_the_first_result(client, db):
    uid, h = _worker(db)
    first = client.post("/employees/clock-in", headers={**h, "Idempotency-Key": "k1"}).json()
    again = client.post("/employees/clock-in", headers={**h, "Idempotency-Key": "k1"}).json()
    assert first["success"] and again["success"] and again.get("replayed")
    assert again["clock_in_time"] == first["clock_in_time"]
    other = client.post("/employees/clock-in", headers={**h, "Idempotency-Key": "k2"}).json()
    assert other == {"success": False, "message": "Already clocked in"}
    assert len(_sessions(db, uid)) == 1


def test_a_retried_clock_out_returns_the_first_result(client, db):
    uid, h = _worker(db)
    assert client.post("/employees/clock-in", headers=h).json()["success"]
    out = {**h, "Idempotency-Key": "out-1", "X-Device-Time": DEVICE}
    first = client.post("/employees/clock-out", headers=out).json()
    again = client.post("/employees/clock-out", headers=out).json()
    assert first["success"] and again["success"] and again.get("replayed")
    assert (again["clock_out_time"], again["worked_seconds"]) == (first["clock_out_time"], first["worked_seconds"])
    [s] = _sessions(db, uid)
    assert s.clock_out_key == "out-1" and s.device_clock_out_at is not None
    # Without the key a second clock-out finds nothing open, as before.
    assert client.post("/employees/clock-out", headers=h).json()["success"] is False
