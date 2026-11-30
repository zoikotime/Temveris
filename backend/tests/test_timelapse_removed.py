"""Task 1.3 (R4, X6): timelapse video is gone.

The MP4 generator wrote predictable files (timelapse_{org}_{user}_{date}.mp4)
that any logged-in user of any tenant could stream or delete by name.
Old-client calls and direct API calls must now reach nothing and write nothing.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database import models
from database.database import Base

BACKEND = Path(__file__).resolve().parents[1]
TIMELAPSE_DIR = BACKEND.parent / "tracker-data" / "timelapse"


@pytest.fixture(scope="module")
def client(engine):
    import main
    Base.metadata.create_all(engine)
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def admin(client, engine):
    from sqlalchemy.orm import sessionmaker
    from app.auth.service import create_access_token
    s = sessionmaker(bind=engine)()
    org = models.Organization(name="TIMELAPSE-REMOVED-ORG")
    s.add(org); s.commit()
    u = models.User(name="tl admin", email=f"tl_{uuid.uuid4().hex}@x.com", password="x",
                    role="admin", is_active=True, organization_id=org.id)
    s.add(u); s.commit()
    out = {"id": u.id, "org": org.id,
           "h": {"Authorization": f"Bearer {create_access_token({'user_id': u.id})}"}}
    s.close()
    return out


def test_no_timelapse_route():
    import main
    assert [r.path for r in main.app.routes if "timelapse" in getattr(r, "path", "")] == []


def test_generator_and_video_dependencies_are_gone():
    from app.screenshots import service
    assert not hasattr(service, "generate_timelapse")
    reqs = (BACKEND / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in ("imageio", "imageio-ffmpeg", "numpy"):
        assert pkg not in reqs, pkg


def _no_api_answered(r):
    """404/405, or the SPA catch-all (main.py serve_spa) for an unknown GET."""
    if r.status_code in (404, 405):
        return True
    return r.status_code == 200 and (
        r.headers.get("content-type", "").startswith("text/html")
        or r.json() == {"detail": "Not Found"})


def test_old_calls_reach_nothing_and_write_nothing(client, admin):
    existed = TIMELAPSE_DIR.exists()
    name = f"timelapse_{admin['org']}_{admin['id']}_2026-11-30.mp4"
    calls = [
        ("POST", f"/api/screenshots/timelapse?user_id={admin['id']}&date=2026-11-30"),
        ("GET", f"/api/screenshots/timelapse/{name}"),
        ("DELETE", f"/api/screenshots/timelapse/{name}"),
    ]
    for method, path in calls:
        r = client.request(method, path, headers=admin["h"])
        assert _no_api_answered(r), (method, path, r.status_code, r.text[:200])
        assert "video" not in r.headers.get("content-type", "")
    if not existed:
        assert not TIMELAPSE_DIR.exists(), "a timelapse directory was created"
    else:
        assert not (TIMELAPSE_DIR / name).exists()
