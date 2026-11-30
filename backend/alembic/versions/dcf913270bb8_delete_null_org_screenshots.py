"""Delete screenshot rows that belong to no organization

Phase 7 task 1.4. The image endpoint used to skip its tenant check for rows
with no organization, so any logged-in user could read them. The exemption is
gone and uploads without an organization are refused; this removes the rows
that were already stored. Their storage objects, if any, can no longer be
reached through the API; removing them from the bucket is a manual step (a
fresh database has none).

Revision ID: dcf913270bb8
Revises: 6fd9e3af1e44
Create Date: 2026-11-30
"""
from alembic import op

revision = "dcf913270bb8"
down_revision = "6fd9e3af1e44"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "DELETE FROM activities "
        "WHERE organization_id IS NULL "
        "AND (file_path IS NOT NULL OR thumbnail IS NOT NULL)"
    )


def downgrade():
    # ponytail: one-way. Deleted rows cannot be restored.
    pass
