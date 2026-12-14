"""Timesheet review workflow

Task 4.5 (F04, F09, R26): a worker submits a week; a reviewer starts review,
then approves, returns or rejects it; an approved or rejected week is locked
until an authorized reopen, which starts a new revision and keeps the old
decision.

* ``timesheets``: one row per worker and week, with its current status.
* ``timesheet_revisions``: one row per submission (or reopen) and its decision.

Nothing to backfill: no timesheet was ever submitted before this revision.

Revision ID: 9c7d8e9f0a1b
Revises: 8b6c7d8e9f0a
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = "9c7d8e9f0a1b"
down_revision = "8b6c7d8e9f0a"
branch_labels = None
depends_on = None


def _user_fk(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def upgrade():
    op.create_table(
        "timesheets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "period_start", name="uq_timesheets_user_period"),
    )
    for col in ("id", "organization_id", "user_id", "status"):
        op.create_index(f"ix_timesheets_{col}", "timesheets", [col])

    op.create_table(
        "timesheet_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timesheet_id", sa.Integer(),
                  sa.ForeignKey("timesheets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        _user_fk("submitted_by"),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        _user_fk("review_started_by"),
        sa.Column("review_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        _user_fk("decided_by"),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reopen_reason", sa.Text(), nullable=True),
        _user_fk("reopened_by"),
        sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("timesheet_id", "revision", name="uq_timesheet_revisions_number"),
    )
    for col in ("id", "organization_id", "timesheet_id"):
        op.create_index(f"ix_timesheet_revisions_{col}", "timesheet_revisions", [col])


def downgrade():
    for col in ("id", "organization_id", "timesheet_id"):
        op.drop_index(f"ix_timesheet_revisions_{col}", table_name="timesheet_revisions")
    op.drop_table("timesheet_revisions")
    for col in ("id", "organization_id", "user_id", "status"):
        op.drop_index(f"ix_timesheets_{col}", table_name="timesheets")
    op.drop_table("timesheets")
