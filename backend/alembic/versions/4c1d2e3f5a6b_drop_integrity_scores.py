"""Drop the per-session integrity (fraud) scores

Handoff X4: no input-based risk or fraud flags. Task 2.2 removed the risk
engine but missed the work-evidence integrity score, which rated a worker's
session on break counts, gaps, "idle spoofing" (active with zero input) and
time inflation. Its routes and scorer are removed; this drops the table so the
stored scores cannot be read back. A table already absent is skipped.

Revision ID: 4c1d2e3f5a6b
Revises: 82bc7b2dcadd
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "4c1d2e3f5a6b"
down_revision = "82bc7b2dcadd"
branch_labels = None
depends_on = None


def upgrade():
    if "integrity_scores" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("integrity_scores")


def downgrade():
    # ponytail: one-way. The dropped fraud scores must not come back.
    pass
