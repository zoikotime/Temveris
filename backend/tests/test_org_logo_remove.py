"""Removing the workspace logo deletes the stored file, not just the DB field,
so the workspace falls back to the default logo with nothing left behind."""
import os
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from database import models
from database.database import Base


def test_remove_logo_deletes_the_file(engine, tmp_path, monkeypatch):
    import main
    from app.auth.service import create_access_token
    from app.storage import service

    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setattr(service, "TRACKER_DATA_DIR", str(tmp_path))
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    org = models.Organization(name="logo-remove")
    s.add(org); s.commit()
    admin = models.User(name="logo admin", email=f"logo_{uuid.uuid4().hex}@x.com", password="x",
                        role="admin", is_active=True, organization_id=org.id)
    s.add(admin); s.commit()
    oid, h = org.id, {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}
    s.close()

    client = TestClient(main.app)
    r = client.post("/org/logo", headers=h, files={"logo": ("logo.png", b"\x89PNG fake", "image/png")})
    assert r.status_code == 200, r.text
    stored = tmp_path / "org" / f"org_{oid}" / "company_logo.png"
    assert stored.exists()

    r = client.delete("/org/logo", headers=h)
    assert r.status_code == 200, r.text
    assert not os.path.exists(stored)
    s = sessionmaker(bind=engine)()
    row = s.query(models.OrgSettings).filter_by(organization_id=oid).one()
    assert row.logo_url is None and row.logo_path is None
    s.close()
