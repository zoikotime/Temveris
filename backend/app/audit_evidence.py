"""Evidence fields and append-only protection for ``audit_logs`` (task 5.1).

Every audit row records who acted, in which role and scope at that moment, from
which channel and request, when the server received it, and the workspace's
local date and timezone. Those fields are filled here, at flush, for every
``AuditLog`` the application writes, so no call site can forget them. The
fields only a call site knows (record version, previous version, delta, reason,
outcome, policy) are passed by the routes that make decisions.

History is append-only:

* in code, a flush that edits or deletes an ``AuditLog`` raises
  ``AuditHistoryError``;
* in PostgreSQL, a trigger refuses ``UPDATE`` and ``DELETE`` on ``audit_logs``.

Two changes stay possible, both outside ordinary use:

* the foreign keys are ``ON DELETE SET NULL``, so deleting a user or a
  workspace may clear ``actor_id`` or ``organization_id`` and nothing else;
* a workspace purge (``app.org.deletion_service``) deletes that workspace's
  rows after calling ``allow_audit_purge``, which lasts for its transaction
  only.

This is not tamper-proof storage: a database owner can still drop the trigger.
It stops the product, and anyone using its database role normally, from
rewriting history.

The DDL constants below are imported by the Alembic revision, so this module
imports nothing from the application at load time.
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Optional, Tuple

TABLE = "audit_logs"
GUARD_FUNCTION = "audit_logs_append_only"
GUARD_TRIGGER = "audit_logs_append_only"
PURGE_SETTING = "temveris.audit_purge"

POSTGRES_APPEND_ONLY_DDL = (
    f"CREATE OR REPLACE FUNCTION {GUARD_FUNCTION}() RETURNS trigger AS $$ "
    f"BEGIN "
    f"  IF TG_OP = 'DELETE' THEN "
    f"    IF current_setting('{PURGE_SETTING}', true) = 'on' THEN RETURN OLD; END IF; "
    f"  ELSIF TG_OP = 'UPDATE' "
    f"    AND (to_jsonb(NEW) - 'actor_id' - 'organization_id') "
    f"        = (to_jsonb(OLD) - 'actor_id' - 'organization_id') "
    f"    AND (NEW.actor_id IS NULL OR NEW.actor_id = OLD.actor_id) "
    f"    AND (NEW.organization_id IS NULL OR NEW.organization_id = OLD.organization_id) THEN "
    f"    RETURN NEW; "
    f"  END IF; "
    f"  RAISE EXCEPTION 'audit_logs is append-only: % refused', TG_OP; "
    f"END; $$ LANGUAGE plpgsql",
    f"CREATE TRIGGER {GUARD_TRIGGER} BEFORE UPDATE OR DELETE ON {TABLE} "
    f"FOR EACH ROW EXECUTE FUNCTION {GUARD_FUNCTION}()",
    f"CREATE TRIGGER {GUARD_TRIGGER}_truncate BEFORE TRUNCATE ON {TABLE} "
    f"FOR EACH STATEMENT EXECUTE FUNCTION {GUARD_FUNCTION}()",
)

POSTGRES_DROP_DDL = (
    f"DROP TRIGGER IF EXISTS {GUARD_TRIGGER}_truncate ON {TABLE}",
    f"DROP TRIGGER IF EXISTS {GUARD_TRIGGER} ON {TABLE}",
    f"DROP FUNCTION IF EXISTS {GUARD_FUNCTION}()",
)

#: The scope a role acts with. Anything else acts on its own records.
SCOPE_BY_ROLE = {
    "super_admin": "platform",
    "owner": "workspace", "admin": "workspace", "hr": "workspace",
    "billing_admin": "workspace",
    "manager": "team",
}

# (channel, reference, received_at) for the request being served, if any.
_SOURCE: ContextVar[Optional[Tuple[str, str, datetime]]] = ContextVar("audit_source", default=None)


class AuditHistoryError(RuntimeError):
    """An attempt to edit or delete an audit record."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def record_request_source(request, call_next):
    """HTTP middleware: remember where this request came from for its audit rows."""
    channel = "desktop" if (request.headers.get("x-client-type") or "").strip().lower() == "desktop" else "web"
    token = _SOURCE.set((channel, f"{request.method} {request.url.path}"[:160], _now()))
    try:
        return await call_next(request)
    finally:
        _SOURCE.reset(token)


def allow_audit_purge(db) -> None:
    """Let this transaction delete audit rows (workspace purge only)."""
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text
        db.execute(text("SELECT set_config(:k, 'on', true)"), {"k": PURGE_SETTING})


def fill(session, row) -> None:
    """Fill the fields the server knows; keep anything the caller set."""
    from database.models import User
    from app import _tz

    channel, reference, received = _SOURCE.get() or ("system", None, _now())
    row.source_channel = row.source_channel or channel
    row.source_reference = row.source_reference or reference
    row.received_at = row.received_at or received
    row.captured_at = row.captured_at or row.received_at
    with session.no_autoflush:
        if row.actor_id is not None and row.actor_role is None:
            actor = session.get(User, row.actor_id)
            role = ((actor.role if actor else None) or "").lower() or None
            row.actor_role = role
            row.actor_scope = row.actor_scope or (SCOPE_BY_ROLE.get(role, "self") if role else None)
        if row.organization_id is not None and row.timezone is None:
            row.timezone = _tz.org_timezone_name(session, row.organization_id)
            captured = row.captured_at if row.captured_at.tzinfo else row.captured_at.replace(tzinfo=timezone.utc)
            row.local_date = row.local_date or captured.astimezone(
                _tz.org_timezone(session, row.organization_id)).date()


def _only_fk_cleared(row) -> bool:
    """True when the only pending change is a foreign key set to NULL."""
    from sqlalchemy import inspect
    for attr in inspect(row).attrs:
        hist = attr.history
        if not hist.has_changes():
            continue
        if attr.key not in ("actor_id", "organization_id", "actor") or any(v is not None for v in hist.added):
            return False
    return True


def guard_flush(session, flush_context, instances) -> None:
    from database.models import AuditLog
    for row in session.deleted:
        if isinstance(row, AuditLog):
            raise AuditHistoryError("Audit records cannot be deleted.")
    for row in session.dirty:
        if isinstance(row, AuditLog) and session.is_modified(row) and not _only_fk_cleared(row):
            raise AuditHistoryError("Audit records cannot be changed. Write a new record instead.")
    for row in session.new:
        if isinstance(row, AuditLog):
            fill(session, row)


def install() -> None:
    from sqlalchemy import event
    from sqlalchemy.orm import Session
    if not event.contains(Session, "before_flush", guard_flush):
        event.listen(Session, "before_flush", guard_flush)
