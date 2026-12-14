"""Task 3.7 (R17, AT18): screenshot retention.

* Expired images are removed from storage and the row loses every reference
  (file and thumbnail); recent images stay.
* A legal hold on the organization, on a worker, or on a worker's offboarding
  case keeps that worker's images.
* A delete that fails keeps the reference so the next run retries it.
* A purge that cannot read the holds deletes nothing.
* Image responses may not be cached; the purge logs counts, never names.
* An admin delete removes the row only once the image is gone.
* Old timelapse MP4s follow the same window and holds.
"""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from database import models
from database.database import Base

_ids = itertools.count(964000)
NOW = datetime.now(timezone.utc)
OLD = NOW - timedelta(days=40)       # past the default 30-day window


@pytest.fixture
def store(tmp_path, monkeypatch):
    import app.storage.service as svc
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setattr(svc, "TRACKER_DATA_DIR", str(tmp_path))
    return tmp_path / "uploads"


@pytest.fixture
def db(engine):
    import app.workspace.audit_governance, app.offboarding.models  # noqa: F401 (hold tables)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def _org(db):
    oid = next(_ids)
    db.add(models.Organization(id=oid, name=f"RT37-{oid}"))
    db.commit()
    return oid


def _shot(db, store, oid, when, uid=None):
    """A worker (new unless given) with one screenshot taken `when`."""
    if uid is None:
        w = models.User(name="rt37", email=f"rt37_{uuid.uuid4().hex}@x.com",
                        password="x", role="employee", is_active=True, organization_id=oid)
        db.add(w); db.commit(); uid = w.id
    name = f"org_{oid}/{uid}_{uuid.uuid4().hex}.webp"
    (store / name).parent.mkdir(parents=True, exist_ok=True)
    (store / name).write_bytes(b"RIFF-image")
    a = models.Activity(user_id=uid, organization_id=oid, timestamp=when,
                        file_path=f"/uploads/{name}", thumbnail=f"/uploads/{name}")
    db.add(a); db.commit()
    return a.id, store / name, uid


def _purge(db, oid):
    from app.storage.retention import purge_expired_screenshots
    return purge_expired_screenshots(db, org_ids=[oid], now=NOW)


def _refs(db, aid):
    db.expire_all()
    a = db.get(models.Activity, aid)
    return a.file_path, a.thumbnail


def test_expired_images_go_and_recent_ones_stay(db, store, capsys):
    oid = _org(db)
    old_id, old_file, uid = _shot(db, store, oid, OLD)
    new_id, new_file, _ = _shot(db, store, oid, NOW - timedelta(days=1), uid)

    assert _purge(db, oid)["cleared"] == 1
    assert not old_file.exists() and _refs(db, old_id) == (None, None)
    assert new_file.exists() and _refs(db, new_id)[0] is not None
    assert old_file.name not in capsys.readouterr().out


def test_legacy_inline_thumbnail_is_cleared(db, store):
    oid = _org(db)
    aid, _, _ = _shot(db, store, oid, OLD)
    a = db.get(models.Activity, aid)
    a.file_path, a.thumbnail = None, "A" * 400       # base64 image held in the row
    db.commit()
    _purge(db, oid)
    assert _refs(db, aid) == (None, None)


def test_organization_hold_keeps_everything(db, store):
    from app.workspace.audit_governance import AuditLegalHold
    oid = _org(db)
    aid, f, _ = _shot(db, store, oid, OLD)
    db.add(AuditLegalHold(organization_id=oid, name="m", matter_ref="M-1", reason="r"))
    db.commit()
    assert _purge(db, oid) == {"cleared": 0, "kept": 0, "held": 1, "videos": 0}
    assert f.exists() and _refs(db, aid)[0] is not None


def test_worker_and_case_holds_keep_that_worker_only(db, store):
    from app.offboarding.models import LegalHold, OffboardingCase
    oid = _org(db)
    held_id, held_file, held_uid = _shot(db, store, oid, OLD)
    case_id, case_file, case_uid = _shot(db, store, oid, OLD)
    free_id, free_file, _ = _shot(db, store, oid, OLD)
    db.add(OffboardingCase(id=f"case_{uuid.uuid4().hex[:8]}", worker_id=case_uid, engagement_id="e"))
    db.commit()
    case = db.query(OffboardingCase).filter_by(worker_id=case_uid).one()
    db.add(LegalHold(id=f"hold_{uuid.uuid4().hex[:8]}", worker_id=held_uid, status="active"))
    db.add(LegalHold(id=f"hold_{uuid.uuid4().hex[:8]}", case_id=case.id, status="active"))
    db.commit()

    assert _purge(db, oid) == {"cleared": 1, "kept": 0, "held": 2, "videos": 0}
    assert held_file.exists() and case_file.exists() and not free_file.exists()
    assert _refs(db, free_id) == (None, None)


def test_failed_delete_keeps_the_reference(db, store, monkeypatch):
    import app.storage.service as svc
    oid = _org(db)
    aid, f, _ = _shot(db, store, oid, OLD)
    monkeypatch.setattr(svc, "remove_objects", lambda bucket, names: set())
    assert _purge(db, oid) == {"cleared": 0, "kept": 1, "held": 0, "videos": 0}
    assert _refs(db, aid)[0] is not None


def test_unreadable_holds_delete_nothing(db, store, monkeypatch):
    import app.storage.retention as ret
    oid = _org(db)
    aid, f, _ = _shot(db, store, oid, OLD)

    def broken(_db):
        raise RuntimeError("hold table unavailable")
    monkeypatch.setattr(ret, "_held", broken)
    with pytest.raises(RuntimeError):
        _purge(db, oid)
    assert f.exists() and _refs(db, aid)[0] is not None


def test_image_response_is_not_cached(engine, db, store, monkeypatch):
    import main
    from app.auth.service import create_access_token
    from app.tracking import router as tracking
    monkeypatch.setattr(tracking, "UPLOAD_DIR", str(store))
    oid = _org(db)
    aid, _, uid = _shot(db, store, oid, NOW)
    h = {"Authorization": f"Bearer {create_access_token({'user_id': uid})}"}
    r = TestClient(main.app).get(f"/api/screenshots/{aid}/image", headers=h)
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "private, no-store"


def test_admin_delete_waits_for_the_image_to_go(db, store, monkeypatch):
    import main
    import app.storage.service as svc
    from app.auth.service import create_access_token
    oid = _org(db)
    aid, f, _ = _shot(db, store, oid, NOW)
    admin = models.User(name="rt37a", email=f"rt37a_{uuid.uuid4().hex}@x.com",
                        password="x", role="admin", is_active=True, organization_id=oid)
    db.add(admin); db.commit()
    h = {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}
    client = TestClient(main.app)

    def deleted_audits():
        db.expire_all()
        return db.query(models.AuditLog).filter_by(action="ScreenshotDeleted", target_id=aid).count()

    real = svc.remove_objects
    monkeypatch.setattr(svc, "remove_objects", lambda bucket, names: set())
    assert client.delete(f"/api/screenshots/{aid}", headers=h).status_code == 503
    assert f.exists() and db.get(models.Activity, aid) is not None and deleted_audits() == 0

    monkeypatch.setattr(svc, "remove_objects", real)
    assert client.delete(f"/api/screenshots/{aid}", headers=h).status_code == 200
    assert not f.exists() and db.get(models.Activity, aid) is None and deleted_audits() == 1


def test_old_timelapse_videos_follow_the_window_and_holds(db, store):
    from app.offboarding.models import LegalHold
    oid = _org(db)
    _, _, uid = _shot(db, store, oid, NOW)
    _, _, held_uid = _shot(db, store, oid, NOW)
    db.add(LegalHold(id=f"hold_{uuid.uuid4().hex[:8]}", worker_id=held_uid, status="active"))
    db.commit()
    videos = store.parent / "timelapse"
    videos.mkdir()
    old, recent = OLD.date().isoformat(), NOW.date().isoformat()
    expired = videos / f"timelapse_{oid}_{uid}_{old}.mp4"
    keep = [videos / f"timelapse_{oid}_{uid}_{recent}.mp4",
            videos / f"timelapse_{oid}_{held_uid}_{old}.mp4",
            videos / f"timelapse_{oid + 999}_{uid}_{old}.mp4"]   # an org this run does not cover
    for f in (expired, *keep):
        f.write_bytes(b"mp4")

    assert _purge(db, oid)["videos"] == 1
    assert not expired.exists() and all(f.exists() for f in keep)


def test_an_upload_logs_no_image_content(db, store, monkeypatch, capsys, caplog):
    import base64, io, logging, os
    import main
    from PIL import Image
    from app.auth.service import create_access_token
    from app.tracking import router as tracking
    monkeypatch.setattr(tracking, "UPLOAD_DIR", str(store))
    oid = _org(db)
    db.add(models.AppSettings(organization_id=oid, key="screenshot_enabled", value="true"))
    w = models.User(name="rt37u", email=f"rt37u_{uuid.uuid4().hex}@x.com",
                    password="x", role="employee", is_active=True, organization_id=oid)
    db.add(w); db.commit()
    db.add(models.ClockSession(user_id=w.id, organization_id=oid, is_active=True,
                               clock_in_time=NOW - timedelta(hours=1)))
    db.commit()
    buf = io.BytesIO()
    Image.frombytes("RGB", (64, 64), os.urandom(64 * 64 * 3)).save(buf, "PNG")
    image = base64.b64encode(buf.getvalue()).decode()
    caplog.set_level(logging.DEBUG)

    h = {"Authorization": f"Bearer {create_access_token({'user_id': w.id})}"}
    r = TestClient(main.app).post("/tracking/screenshot", headers=h,
                                  json={"timestamp": NOW.isoformat(), "image": image})
    assert r.status_code == 200 and r.json().get("uploaded"), r.text
    out = capsys.readouterr()
    logs = out.out + out.err + caplog.text
    assert "[bg-upload]" in logs                      # the upload did log
    assert all(image[i:i + 32] not in logs for i in range(0, len(image) - 32, 256))


def test_startup_log_masks_the_database_password():
    import os, subprocess, sys
    env = {**os.environ, "DATABASE_URL": "postgresql://user:PW-must-not-print@db.invalid:5432/x"}
    out = subprocess.run([sys.executable, "-c", "import database.database"], env=env,
                         capture_output=True, text=True, timeout=60)
    assert "DATABASE_URL loaded" in out.stdout
    assert "PW-must-not-print" not in out.stdout + out.stderr
