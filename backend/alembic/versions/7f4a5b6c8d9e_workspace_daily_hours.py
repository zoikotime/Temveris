"""Daily hours become workspace data

Task 4.3 (R24): the product no longer carries built-in daily hours (8h for
full-time, 4h for part-time, 8h for anything else, plus the "8:45" risk
threshold). A workspace without configured hours has no daily target.

Existing workspaces keep the hours they ran on: each gets an org-tier
``expected_work_durations`` map holding what it resolved to before, its own
entries first, then full_time 8:00 and part_time 4:00, and for every other
employment type (contract, intern and any type its people carry) its explicit
``work_hours_threshold`` or 8:00. New workspaces start with "Not set".

The old ``work_hours_threshold`` rows are left in place, unread.

Revision ID: 7f4a5b6c8d9e
Revises: 6e3f4a5b7c8d
Create Date: 2026-12-14
"""
import json
import re

from alembic import op
import sqlalchemy as sa

revision = "7f4a5b6c8d9e"
down_revision = "6e3f4a5b7c8d"
branch_labels = None
depends_on = None

_KEY = "expected_work_durations"
_ALIASES = {"fulltime": "full_time", "ft": "full_time", "full": "full_time",
            "parttime": "part_time", "pt": "part_time", "part": "part_time"}


def _norm(value):
    key = re.sub(r"[\s-]+", "_", (value or "").strip().lower())
    return _ALIASES.get(key, key) or "full_time"


def _hhmm(value):
    m = re.fullmatch(r"\s*(\d{1,2}):([0-5]\d)\s*", str(value or ""))
    return f"{int(m.group(1))}:{m.group(2)}" if m and 0 < int(m.group(1)) * 60 + int(m.group(2)) <= 1440 else None


def _org_value(conn, org_id, key):
    return conn.execute(sa.text(
        "SELECT value FROM app_settings WHERE organization_id = :o AND key = :k "
        "AND team_key IS NULL AND user_id IS NULL"), {"o": org_id, "k": key}).scalar()


def upgrade():
    conn = op.get_bind()
    for (org_id,) in conn.execute(sa.text("SELECT id FROM organizations")).fetchall():
        try:
            own = json.loads(_org_value(conn, org_id, _KEY) or "{}")
        except ValueError:
            own = {}
        own = own if isinstance(own, dict) else {}
        other = _hhmm(_org_value(conn, org_id, "work_hours_threshold")) or "8:00"
        types = {_norm(t) for (t,) in conn.execute(sa.text(
            "SELECT DISTINCT employment_type FROM users WHERE organization_id = :o"),
            {"o": org_id}).fetchall()}
        merged = {"full_time": "8:00", "part_time": "4:00"}
        merged.update({t: other for t in (types | {"contract", "intern"})
                       if t not in merged})
        merged.update({_norm(k): v for k, v in own.items() if _hhmm(v)})
        params = {"o": org_id, "k": _KEY, "v": json.dumps(merged, sort_keys=True)}
        updated = conn.execute(sa.text(
            "UPDATE app_settings SET value = :v WHERE organization_id = :o "
            "AND key = :k AND team_key IS NULL AND user_id IS NULL"), params).rowcount
        if not updated:
            conn.execute(sa.text(
                "INSERT INTO app_settings (organization_id, team_key, user_id, key, value, updated_at) "
                "VALUES (:o, NULL, NULL, :k, :v, CURRENT_TIMESTAMP)"), params)


def downgrade():
    # The seeded map holds exactly what the old built-in defaults produced,
    # so the earlier code reads the same hours from it: nothing to undo.
    pass
