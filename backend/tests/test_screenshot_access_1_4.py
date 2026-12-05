"""Task 1.4 (R5): screenshots are private and served only by the
authenticated, tenant-checked image endpoint.

* The screenshots bucket was public, /uploads/{file} redirected to it with no
  token, and local mode mounted the folder as public static files.
* The image endpoint skipped its tenant check for rows with no organization.
"""
from __future__ import annotations

import base64
import importlib.util
import itertools
import pathlib
import uuid
from datetime import datetime, timezone

import pytest
import sqlalchemy as sa
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient

from database import models
from database.database import Base

_ids = itertools.count(952000)
_MIG = (pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions"
        / "dcf913270bb8_delete_null_org_screenshots.py")
# A legacy base64 thumbnail (> 200 chars). PNG, because base64 JPEG starts with
# "/9j/" and the endpoint's legacy check takes a leading "/" for a path.
THUMB = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 300).decode()


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def world(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    out = {}
    for tag in ("A", "B"):
        oid = next(_ids)
        s.add(models.Organization(id=oid, name=f"SS14-ORG-{tag}"))
        s.commit()
        admin = models.User(name=f"ss14 admin {tag}", email=f"ss14a_{tag}_{uuid.uuid4().hex}@x.com",
                            password="x", role="admin", is_active=True, organization_id=oid)
        s.add(admin); s.commit()
        shot = models.Activity(user_id=admin.id, organization_id=oid, app_name="x",
                               timestamp=datetime.now(timezone.utc), thumbnail=THUMB)
        s.add(shot); s.commit()
        out[tag] = {"org": oid, "shot": shot.id,
                    "h": {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}}
    orphan_owner = models.User(name="no-org user", email=f"ss14n_{uuid.uuid4().hex}@x.com",
                               password="x", role="employee", is_active=True, organization_id=None)
    s.add(orphan_owner); s.commit()
    # Clocked in, so the upload reaches the organization check rather than
    # stopping at the existing open-session check.
    s.add(models.ClockSession(user_id=orphan_owner.id, organization_id=None, is_active=True,
                              clock_in_time=datetime.now(timezone.utc)))
    s.commit()
    orphan = models.Activity(user_id=orphan_owner.id, organization_id=None, app_name="x",
                             timestamp=datetime.now(timezone.utc), thumbnail=THUMB)
    s.add(orphan); s.commit()
    out["orphan"] = orphan.id
    out["noorg_user"] = orphan_owner.id
    out["noorg_h"] = {"Authorization": f"Bearer {create_access_token({'user_id': orphan_owner.id})}"}
    s.close()
    return out


def test_screenshots_bucket_is_private():
    from app.storage import SCREENSHOTS
    assert SCREENSHOTS.public is False


def test_no_uploads_route_or_mount():
    import main
    assert [getattr(r, "path", "") for r in main.app.routes
            if getattr(r, "path", "").startswith("/uploads")] == []


def test_uploads_url_serves_no_image_without_a_token(client):
    r = client.get("/uploads/org_1/1_1700000000000.webp", follow_redirects=False)
    assert r.status_code not in (301, 302, 303, 307, 308)
    assert not r.headers.get("content-type", "").startswith("image/")


def test_image_needs_a_token(client, world):
    assert client.get(f"/api/screenshots/{world['A']['shot']}/image").status_code in (401, 403)


def test_own_tenant_image_is_served_privately(client, world):
    r = client.get(f"/api/screenshots/{world['A']['shot']}/image", headers=world["A"]["h"])
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/")
    assert r.headers.get("cache-control") == "private, no-store"


def test_local_storage_image_is_served(client, world, engine, tmp_path, monkeypatch):
    """Local mode: the endpoint reads the file from the folder the uploader writes to."""
    import app.tracking.router as tracking
    from sqlalchemy.orm import sessionmaker
    monkeypatch.setattr(tracking, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    oid = world["A"]["org"]
    (tmp_path / f"org_{oid}").mkdir()
    (tmp_path / f"org_{oid}" / "1_1.webp").write_bytes(b"RIFFlocal-image")
    s = sessionmaker(bind=engine)()
    owner = s.get(models.Activity, world["A"]["shot"]).user_id
    shot = models.Activity(user_id=owner, organization_id=oid, app_name="x",
                           timestamp=datetime.now(timezone.utc), file_path=f"/uploads/org_{oid}/1_1.webp")
    s.add(shot); s.commit(); sid = shot.id; s.close()
    r = client.get(f"/api/screenshots/{sid}/image", headers=world["A"]["h"])
    assert r.status_code == 200, r.text
    assert r.content == b"RIFFlocal-image"


def test_other_tenant_image_is_404(client, world):
    r = client.get(f"/api/screenshots/{world['B']['shot']}/image", headers=world["A"]["h"])
    assert r.status_code == 404


def test_no_org_row_is_readable_by_nobody(client, world):
    for tag in ("A", "B"):
        r = client.get(f"/api/screenshots/{world['orphan']}/image", headers=world[tag]["h"])
        assert r.status_code == 404, tag


def test_upload_without_an_organization_is_refused_and_stores_nothing(client, world, engine):
    def count():
        with engine.connect() as c:
            return c.execute(sa.text("SELECT COUNT(*) FROM activities WHERE user_id = :u"),
                             {"u": world["noorg_user"]}).scalar()
    before = count()
    r = client.post("/tracking/screenshot", headers=world["noorg_h"],
                    json={"image": "", "timestamp": "2026-11-30T10:00:00Z"})
    assert r.status_code == 403, r.text
    assert count() == before


def test_migration_deletes_only_no_org_rows_with_an_image():
    spec = importlib.util.spec_from_file_location("mig_dcf9", _MIG)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    eng = sa.create_engine("sqlite:///:memory:")
    with eng.begin() as conn:
        conn.execute(sa.text("CREATE TABLE activities (id INTEGER PRIMARY KEY, "
                             "organization_id INTEGER, file_path TEXT, thumbnail TEXT)"))
        conn.execute(sa.text(
            "INSERT INTO activities VALUES (1, NULL, '/uploads/a.webp', NULL), "
            "(2, NULL, NULL, 'b64'), (3, NULL, NULL, NULL), (4, 7, '/uploads/org_7/d.webp', NULL)"))
        mig.op = Operations(MigrationContext.configure(connection=conn))
        mig.upgrade()
        left = [r[0] for r in conn.execute(sa.text("SELECT id FROM activities ORDER BY id"))]
    assert left == [3, 4]
