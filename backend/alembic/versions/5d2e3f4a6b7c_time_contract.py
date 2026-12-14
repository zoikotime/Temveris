"""One open session per worker; zone, local date, device time, idempotency keys

Task 4.1 (R20, R27):
* A partial unique index allows one open clock session per worker. A row lock
  cannot stop two simultaneous first clock-ins (there is no row to lock yet);
  the index can.
* Each session records the workspace's IANA zone and the local work date at
  clock-in, the device's own times (evidence; the server's clock decides), and
  the Idempotency-Key of the clock-in and clock-out requests so a retry returns
  the first result.

If a worker already has two open sessions the upgrade stops and names how many
workers: closing one would invent a clock-out, which the time contract forbids.
Resolve them through a correction first.

Revision ID: 5d2e3f4a6b7c
Revises: 4c1d2e3f5a6b
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = "5d2e3f4a6b7c"
down_revision = "4c1d2e3f5a6b"
branch_labels = None
depends_on = None

_OPEN = sa.text("clock_out_time IS NULL")
_COLUMNS = (
    ("time_zone", sa.String(64)),
    ("local_date", sa.Date()),
    ("device_clock_in_at", sa.DateTime(timezone=True)),
    ("device_clock_out_at", sa.DateTime(timezone=True)),
    ("clock_in_key", sa.String(80)),
    ("clock_out_key", sa.String(80)),
)


def upgrade():
    bind = op.get_bind()
    dupes = bind.execute(sa.text(
        "SELECT count(*) FROM (SELECT user_id FROM clock_sessions "
        "WHERE clock_out_time IS NULL GROUP BY user_id HAVING count(*) > 1) d"
    )).scalar() or 0
    if dupes:
        raise RuntimeError(
            f"{dupes} worker(s) have more than one open clock session. Close the "
            "extras through a time correction, then run this migration again."
        )
    have = {c["name"] for c in sa.inspect(bind).get_columns("clock_sessions")}
    for name, type_ in _COLUMNS:
        if name not in have:
            op.add_column("clock_sessions", sa.Column(name, type_, nullable=True))
    op.create_index("uq_clock_sessions_one_open", "clock_sessions", ["user_id"], unique=True,
                    postgresql_where=_OPEN, sqlite_where=_OPEN)
    op.create_index("ix_clock_sessions_user_in_key", "clock_sessions", ["user_id", "clock_in_key"])
    op.create_index("ix_clock_sessions_user_out_key", "clock_sessions", ["user_id", "clock_out_key"])


def downgrade():
    op.drop_index("ix_clock_sessions_user_out_key", table_name="clock_sessions")
    op.drop_index("ix_clock_sessions_user_in_key", table_name="clock_sessions")
    op.drop_index("uq_clock_sessions_one_open", table_name="clock_sessions")
    for name, _ in reversed(_COLUMNS):
        op.drop_column("clock_sessions", name)
