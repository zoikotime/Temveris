"""Remove the proof-of-work (POW) tables

Phase 7 task 1.2 removes the POW module entirely: its routes, models and
data. `work_records` held GPS coordinates and was readable across tenants;
`fraud_events` held fraud flags derived from those records.

Revision ID: 6fd9e3af1e44
Revises: b5f2a8c47d93
Create Date: 2026-11-30
"""
from alembic import op

revision = "6fd9e3af1e44"
down_revision = "b5f2a8c47d93"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("DROP TABLE IF EXISTS fraud_events")
    op.execute("DROP TABLE IF EXISTS work_records")


def downgrade():
    # ponytail: one-way. The module is gone, so there is nothing to restore into.
    pass
