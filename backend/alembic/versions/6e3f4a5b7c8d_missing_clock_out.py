"""Flag a missing punch instead of inventing a clock-out

Task 4.2 (R19): a forgotten session used to be closed at the end of its local
day and counted as worked until midnight. It now stays without a clock-out and
carries clock_out_missing: it counts no worked time, it is no longer the
worker's open session, and an admin sets the real clock-out.

* The one-open-session index (4.1) skips missing punches, so the worker can
  start a new day beside one.
* Sessions already closed at midnight that way (their last clock-out boundary
  event is STALE_AUTOCLOSE) keep that instant, are flagged, and lose the
  invented total.

Revision ID: 6e3f4a5b7c8d
Revises: 5d2e3f4a6b7c
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = "6e3f4a5b7c8d"
down_revision = "5d2e3f4a6b7c"
branch_labels = None
depends_on = None

_OPEN_BEFORE = "clock_out_time IS NULL"
_OPEN_AFTER = "clock_out_time IS NULL AND clock_out_missing = false"

_BACKFILL = sa.text("""
    UPDATE clock_sessions SET clock_out_missing = TRUE, total_seconds = 0
    WHERE clock_out_time IS NOT NULL AND id IN (
        SELECT e.session_id FROM clock_session_boundary_event e
        WHERE e.boundary = 'clock_out' AND e.provenance = 'STALE_AUTOCLOSE'
          AND NOT EXISTS (
              SELECT 1 FROM clock_session_boundary_event later
              WHERE later.session_id = e.session_id
                AND later.boundary = 'clock_out'
                AND later.sequence > e.sequence))
""")


def _one_open_index(where):
    op.drop_index("uq_clock_sessions_one_open", table_name="clock_sessions")
    op.create_index("uq_clock_sessions_one_open", "clock_sessions", ["user_id"],
                    unique=True, postgresql_where=sa.text(where),
                    sqlite_where=sa.text(where))


def upgrade():
    op.add_column("clock_sessions", sa.Column(
        "clock_out_missing", sa.Boolean(), nullable=False,
        server_default=sa.false()))
    op.execute(_BACKFILL)
    _one_open_index(_OPEN_AFTER)


def downgrade():
    # A flagged open session would break the narrower index: the downgrade
    # refuses rather than inventing clock-outs for them.
    flagged_open = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM clock_sessions "
        "WHERE clock_out_time IS NULL AND clock_out_missing")).scalar()
    if flagged_open:
        raise RuntimeError(
            f"{flagged_open} missing punch(es) have no clock-out; set them "
            "before downgrading.")
    _one_open_index(_OPEN_BEFORE)
    op.drop_column("clock_sessions", "clock_out_missing")
