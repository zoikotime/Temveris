"""Audit evidence fields; audit_logs append-only

Task 5.1 (F10, R28, Spec E): audit rows gain the actor's role and scope at the
time, source channel and reference, received and captured time, the workspace's
local date and timezone, record and previous version, delta, reason, outcome
and policy. PostgreSQL refuses UPDATE, DELETE and TRUNCATE on audit_logs except
a foreign key set to NULL and a workspace purge (app.audit_evidence).

Existing rows keep NULL in the new columns: what was true when they were
written was not recorded, and it is not reconstructed now.

Revision ID: ad5e1f0b2c31
Revises: 9c7d8e9f0a1b
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

from app.audit_evidence import POSTGRES_APPEND_ONLY_DDL, POSTGRES_DROP_DDL

revision = "ad5e1f0b2c31"
down_revision = "9c7d8e9f0a1b"
branch_labels = None
depends_on = None

COLUMNS = (
    ("actor_role", sa.String(30)),
    ("actor_scope", sa.String(20)),
    ("source_channel", sa.String(20)),
    ("source_reference", sa.String(160)),
    ("received_at", sa.DateTime(timezone=True)),
    ("captured_at", sa.DateTime(timezone=True)),
    ("local_date", sa.Date()),
    ("timezone", sa.String(64)),
    ("record_version", sa.Integer()),
    ("previous_version", sa.Integer()),
    ("delta", sa.JSON()),
    ("reason", sa.Text()),
    ("outcome", sa.String(30)),
    ("policy_ref", sa.String(80)),
    ("policy_version", sa.String(40)),
)


def _postgres():
    return op.get_bind().dialect.name == "postgresql"


def upgrade():
    with op.batch_alter_table("audit_logs") as batch:
        for name, type_ in COLUMNS:
            batch.add_column(sa.Column(name, type_, nullable=True))
    if _postgres():
        for stmt in POSTGRES_APPEND_ONLY_DDL:
            op.execute(stmt)


def downgrade():
    if _postgres():
        for stmt in POSTGRES_DROP_DDL:
            op.execute(stmt)
    with op.batch_alter_table("audit_logs") as batch:
        for name, _type in reversed(COLUMNS):
            batch.drop_column(name)
