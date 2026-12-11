"""Drop the per-sample productivity score; store the real daily Active %

Phase 7 task 2.2 (handoff X4: no activity scores or rankings).
- activities.productivity_score was an input-volume score per sample. Dropped.
- activity_daily_scores.active_pct held a keyboard+mouse "display band"
  (65% floor). It is rewritten to the real active/worked ratio
  (raw_active_pct) under the default 95% daily cap, which is what the engine
  stores from now on.

Revision ID: 82bc7b2dcadd
Revises: be1e3ea752ce
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "82bc7b2dcadd"
down_revision = "be1e3ea752ce"
branch_labels = None
depends_on = None


def upgrade():
    insp = sa.inspect(op.get_bind())
    tables = set(insp.get_table_names())
    if "activities" in tables and "productivity_score" in {
            c["name"] for c in insp.get_columns("activities")}:
        op.drop_column("activities", "productivity_score")
    if "activity_daily_scores" in tables:
        op.execute(
            "UPDATE activity_daily_scores SET active_pct = CASE "
            "WHEN COALESCE(raw_active_pct, 0) > 95 THEN 95 "
            "ELSE COALESCE(raw_active_pct, 0) END"
        )


def downgrade():
    # ponytail: one-way. The score is not recreated.
    pass
