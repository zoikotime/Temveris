from fastapi import APIRouter, Depends, Query, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import date, datetime, timezone
import base64
import os
import requests

from database.database import get_db
from database import models
from . import service, schemas
from app.storage import (
    backend_name as _storage_backend,
    signed_url as _signed_url,
    SCREENSHOTS as _SCR,
)
from app.auth.service import get_current_user, get_current_organization
from app.client_ip import client_ip
from app.rate_limit import limiter

router = APIRouter(tags=["Screenshots"])

#: Roles that review every worker's screenshots in their own organization.
ORG_WIDE_REVIEWERS = ("admin", "hr")
#: Deleting screenshot evidence is an admin-only permission.
DELETE_ROLES = ("admin",)


def _reviewable_user_ids(db: Session, viewer: models.User) -> Optional[set]:
    """Whose screenshots `viewer` may see. None means every worker in the
    viewer's organization (admin, HR). Otherwise: the viewer's own, plus, for a
    manager, every worker whose User.team names a team in the same
    organization that the manager heads (trimmed, case-insensitive match)."""
    role = (viewer.role or "").lower()
    if role in ORG_WIDE_REVIEWERS:
        return None
    ids = {viewer.id}
    if role == "manager":
        # ponytail: matches the free-text User.team to Team.name; a site model
        # or an explicit assignment table is an open F02 gap.
        names = {(n or "").strip().lower() for (n,) in db.query(models.Team.name).filter(
            models.Team.organization_id == viewer.organization_id,
            models.Team.head_user_id == viewer.id)} - {""}
        if names:
            ids.update(i for (i,) in db.query(models.User.id).filter(
                models.User.organization_id == viewer.organization_id,
                func.lower(func.trim(models.User.team)).in_(names)))
    return ids


def _audit(db: Session, request: Request, actor: models.User, action: str,
           target_id: Optional[int], payload: dict) -> None:
    """Add one AuditLog row for a screenshot list, view or delete; the caller commits."""
    db.add(models.AuditLog(
        organization_id=actor.organization_id, actor_id=actor.id, target_id=target_id,
        entity="Screenshot", action=action, payload=payload,
        ip_address=client_ip(request) if request is not None else None))


def _extract_filename(file_path: Optional[str]) -> Optional[str]:
    if not file_path:
        return None
    return file_path.replace("\\", "/").split("/")[-1]


# A browser copy must not outlive a retention or admin delete (task 3.7).
_NO_STORE = {"Cache-Control": "private, no-store"}


def _looks_like_base64_blob(value: Optional[str]) -> bool:
    if not value:
        return False
    if value.startswith("/") or value.startswith("http"):
        return False
    return len(value) > 200


@router.get("/screenshots", response_model=List[schemas.ScreenshotOut])
def list_screenshots(
    user_id: Optional[int] = Query(None),
    date_filter: Optional[date] = Query(None, alias="date"),
    is_active: Optional[bool] = Query(None),
    sort: str = Query("newest"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    current_org: models.Organization = Depends(get_current_organization),
):
    scope = _reviewable_user_ids(db, current_user)
    if scope is not None and user_id is not None and user_id not in scope:
        rows = []
    else:
        rows = service.get_screenshots(
            db,
            organization_id=current_org.id,
            user_id=user_id,
            date_filter=date_filter,
            is_active=is_active,
            sort=sort,
            skip=skip,
            limit=limit,
            user_ids=scope,
        )
    _audit(db, request, current_user, "ScreenshotListViewed", None, {
        "user_id": user_id, "date": str(date_filter) if date_filter else None,
        "count": len(rows), "screenshot_ids": [act.id for act, _ in rows]})
    db.commit()

    return [
        schemas.ScreenshotOut(
            id=act.id,
            user_id=act.user_id,
            employee_name=emp_name,
            timestamp=act.timestamp,
            # FIXED: The screenshots router is mounted at /api, so the image
            # endpoint lives at /api/screenshots/{id}/image (NOT /screenshots/...).
            # The frontend prepends API_BASE to this value, so we need the
            # full path including the /api prefix.
            file_url=f"/api/screenshots/{act.id}/image",
            thumbnail=None,  # remove base64 usage
            mouse_clicks=act.mouse_clicks or 0,
            key_presses=act.key_presses or 0,
            idle_seconds=act.idle_seconds or 0,
            is_active=bool(act.is_active),
        )
        for act, emp_name in rows
    ]


@router.get("/screenshots/mine", response_model=List[schemas.ScreenshotOut])
def list_my_screenshots(
    date_filter: Optional[date] = Query(None, alias="date"),
    sort: str = Query("newest"),
    limit: int = Query(100, ge=1, le=500),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    current_org: models.Organization = Depends(get_current_organization),
):
    """The caller's own screenshots (worker dashboard). The user comes from the
    token, never from the request."""
    return list_screenshots(
        user_id=current_user.id, date_filter=date_filter, is_active=None,
        sort=sort, skip=0, limit=limit, request=request, db=db,
        current_user=current_user, current_org=current_org)


@router.get("/screenshots/deleted")
def list_deleted_screenshots(
    user_id: int = Query(...),
    date_filter: date = Query(..., alias="date"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    current_org: models.Organization = Depends(get_current_organization),
):
    """When deleted stills of one worker's day were taken, so playback can
    mark them (AT15). Read from the delete audit; no image is involved."""
    scope = _reviewable_user_ids(db, current_user)
    if scope is not None and user_id not in scope:
        return []
    from app._tz import local_day_bounds                        # noqa: PLC0415
    start, end = local_day_bounds(db, current_org.id, date_filter)
    rows = db.query(models.AuditLog).filter(
        models.AuditLog.organization_id == current_org.id,
        models.AuditLog.entity == "Screenshot",
        models.AuditLog.action == "ScreenshotDeleted",
        models.AuditLog.created_at >= start,   # a still is deleted after it is taken
    ).all()
    out = []
    for a in rows:
        p = a.payload or {}
        try:
            ts = datetime.fromisoformat(p["timestamp"])
        except (KeyError, TypeError, ValueError):
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if p.get("user_id") == user_id and start <= ts < end:
            out.append({"id": a.target_id, "timestamp": ts})
    return sorted(out, key=lambda r: r["timestamp"])


@router.get("/screenshots/{screenshot_id}/image")
@limiter.exempt
def get_screenshot_image(
    request: Request,
    screenshot_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    current_org: models.Organization = Depends(get_current_organization),
):
    act = db.query(models.Activity).filter(models.Activity.id == screenshot_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Screenshot not found")

    # Org isolation: return 404 (not 403) to avoid leaking cross-org IDs.
    # A row with no organization belongs to no tenant, so nobody may read it.
    if act.organization_id != current_org.id:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    # Reviewer scope: own evidence, a manager's own teams, or admin/HR.
    scope = _reviewable_user_ids(db, current_user)
    if scope is not None and act.user_id not in scope:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    _audit(db, request, current_user, "ScreenshotViewed", act.id, {"user_id": act.user_id})
    db.commit()

    # 1. SUPABASE: the bucket is private. Sign for 60 s, fetch server-side and
    # stream the bytes; the signed URL never reaches the client.
    if _storage_backend() == "supabase":
        target = act.file_path or act.thumbnail

        if target and not _looks_like_base64_blob(target):
            fp = target.replace("\\", "/")
            # Preserve org-prefix path (e.g. "org_1/80_123.webp")
            relative = fp[len("/uploads/"):] if fp.startswith("/uploads/") else fp.split("/")[-1]

            if relative:
                url = _signed_url(_SCR, relative, expires_in=60)
                db.close()  # release pool slot before network call
                if url:
                    try:
                        res = requests.get(url, timeout=10)
                        if res.status_code == 200:
                            return Response(
                                content=res.content, media_type="image/jpeg",
                                headers=_NO_STORE,
                            )
                    except Exception:
                        pass

    # 2. LEGACY BASE64 (old data only)
    thumb = getattr(act, "thumbnail", None)
    if _looks_like_base64_blob(thumb):
        try:
            img_bytes = base64.b64decode(thumb)
            return Response(content=img_bytes, media_type="image/jpeg", headers=_NO_STORE)
        except Exception:
            pass

    # 3. LOCAL STORAGE — support org-prefixed subdirectory paths
    if act.file_path:
        # The folder the uploader writes to (it resolved one level higher
        # here before, so local-mode images were never found).
        from app.tracking.router import UPLOAD_DIR
        fp = act.file_path.replace("\\", "/")
        uploads_root = os.path.normpath(UPLOAD_DIR)
        # Use relative path to handle both /uploads/file.webp and
        # /uploads/org_1/file.webp storage layouts
        relative = fp[len("/uploads/"):] if fp.startswith("/uploads/") else os.path.basename(fp)
        disk_path = os.path.normpath(os.path.join(uploads_root, relative))

        # Guard against path traversal
        if disk_path.startswith(uploads_root + os.sep) or disk_path == uploads_root:
            if os.path.isfile(disk_path):
                with open(disk_path, "rb") as f:
                    return Response(content=f.read(), media_type="image/jpeg", headers=_NO_STORE)

    raise HTTPException(status_code=404, detail="Image not available")


@router.delete("/screenshots/{screenshot_id}")
def delete_screenshot(
    screenshot_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    current_org: models.Organization = Depends(get_current_organization),
):
    if (current_user.role or "").lower() not in DELETE_ROLES:
        raise HTTPException(status_code=403, detail="Only an admin can delete screenshots")
    act = db.query(models.Activity).filter(
        models.Activity.id == screenshot_id,
        models.Activity.organization_id == current_org.id,
    ).first()
    if not act:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    # Added before the delete so the service's commit writes both together.
    _audit(db, request, current_user, "ScreenshotDeleted", act.id, {
        "user_id": act.user_id,
        "timestamp": act.timestamp.isoformat() if act.timestamp else None})
    try:
        ok = service.delete_screenshot(db, screenshot_id, organization_id=current_org.id)
    except service.ImageNotDeleted:
        db.rollback()
        raise HTTPException(status_code=503, detail="The image could not be deleted from storage. Try again.")
    if not ok:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    return {"success": True}
