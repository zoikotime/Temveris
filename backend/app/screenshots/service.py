from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, or_
from database import models
from typing import Optional
from datetime import date
import os


def _file_url(file_path: Optional[str]) -> str:
    """Convert stored file_path to a relative URL that resolves correctly on any domain.
    Handles both:
      - new style: '/uploads/filename.png'  (stored as relative URL)
      - old style: 'C:/Users/.../filename.png'  (stored as OS path)
    Returns a root-relative URL so it works on localhost AND production cloud deployments.
    """
    if not file_path:
        return ""
    fp = file_path.replace("\\", "/")
    if fp.startswith("/uploads/"):
        return fp  # already root-relative: /uploads/filename.png
    # fallback: extract just the filename
    filename = fp.split("/")[-1]
    return f"/uploads/{filename}"


def get_screenshots(
    db: Session,
    organization_id: Optional[int] = None,
    user_id: Optional[int] = None,
    date_filter: Optional[date] = None,
    is_active: Optional[bool] = None,
    sort: str = "newest",
    skip: int = 0,
    limit: int = 100,
    user_ids=None,
):
    """
    Returns list of (Activity, employee_name) tuples with optional filters.
    `user_ids`, when given, limits rows to those workers (the viewer's scope).
    """
    q = (
        db.query(models.Activity, models.User.name.label("employee_name"))
        .outerjoin(models.User, models.Activity.user_id == models.User.id)
    )

    if organization_id is not None:
        q = q.filter(models.Activity.organization_id == organization_id)

    if user_id is not None:
        q = q.filter(models.Activity.user_id == user_id)

    if user_ids is not None:
        q = q.filter(models.Activity.user_id.in_(list(user_ids)))

    # Stills only. A row without an image (input only, or a capture that
    # failed) is a gap in playback, and the viewer marks gaps (R30).
    q = q.filter(or_(models.Activity.file_path != None,   # noqa: E711
                     models.Activity.thumbnail != None))  # noqa: E711

    if date_filter is not None:
        # The workspace's calendar day, not the UTC one (R30).
        from app._tz import local_day_bounds                    # noqa: PLC0415
        start, end = local_day_bounds(db, organization_id, date_filter)
        q = q.filter(models.Activity.timestamp >= start, models.Activity.timestamp < end)

    if is_active is not None:
        q = q.filter(models.Activity.is_active == is_active)

    order = desc(models.Activity.timestamp) if sort == "newest" else asc(models.Activity.timestamp)
    q = q.order_by(order)

    return q.offset(skip).limit(limit).all()


def delete_screenshot(
    db: Session,
    screenshot_id: int,
    organization_id: Optional[int] = None,
) -> bool:
    act = db.query(models.Activity).filter(models.Activity.id == screenshot_id).first()
    if not act:
        return False

    # Org isolation: treat cross-org access as not-found to avoid leaking existence
    if organization_id is not None and act.organization_id != organization_id:
        return False

    # Delete the image from storage (Supabase bucket in prod, disk locally).
    # We try both file_path and thumbnail in case they point at different
    # objects (legacy rows sometimes differ).
    try:
        from app.storage import delete_object, backend_name, SCREENSHOTS

        def _filename_of(path: Optional[str]) -> Optional[str]:
            if not path:
                return None
            # Skip base64 blobs that legacy rows may still have in `thumbnail`
            if not path.startswith("/") and len(path) > 200:
                return None
            # Preserve org-prefixed relative path (e.g. "org_1/80_123.webp")
            # so the storage layer deletes from the correct bucket path.
            relative = path.replace("\\", "/")
            prefix = "/uploads/"
            if relative.startswith(prefix):
                return relative[len(prefix):]
            return relative.split("/")[-1]

        for path in {_filename_of(act.file_path), _filename_of(getattr(act, "thumbnail", None))}:
            if path:
                try:
                    delete_object(SCREENSHOTS, path)
                except Exception:
                    pass  # object may already be gone — non-fatal

        # Legacy local-disk paths that were written before storage abstraction
        if backend_name() == "local" and act.file_path and os.path.exists(act.file_path):
            try:
                os.remove(act.file_path)
            except OSError:
                pass
    except Exception:
        # Deletion of the object must never block deletion of the DB row
        pass

    db.delete(act)
    db.commit()
    return True