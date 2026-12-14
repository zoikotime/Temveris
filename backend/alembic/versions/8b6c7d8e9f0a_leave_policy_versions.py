"""Leave policy becomes effective-dated workspace data

Task 4.4 (F07, R24): the shipped leave catalogue carried one company's
entitlements (15 days a year at 1.25 a month, 182 days maternity, ...). It now
carries only types and rules; entitlement, accrual, proration, carry-over and
negative balance are each workspace's own policy, stored as dated versions.

* ``leave_policy_versions``: one row per (organization, effective_from).
* ``leave_requests.leave_hours``: a request's cost in hours, for leave types
  counted in hours.
* Every existing organization gets a first version holding what it ran on:
  the former catalogue entitlements with its own ``leave_policies`` settings
  row laid over them, so balances do not move. New organizations start with
  entitlements "Not set".

Revision ID: 8b6c7d8e9f0a
Revises: 7f4a5b6c8d9e
Create Date: 2026-12-14
"""
import json
from datetime import date

from alembic import op
import sqlalchemy as sa

revision = "8b6c7d8e9f0a"
down_revision = "7f4a5b6c8d9e"
branch_labels = None
depends_on = None

FIRST_VERSION = date(2000, 1, 1)

# The entitlements the catalogue shipped with until this revision.
_FORMER = {
    "Annual Leave": (15, 1.25), "Casual Leave": (15, 0), "Sick Leave": (15, 0),
    "Compensatory Leave": (0, 0), "Maternity Leave": (182, 0),
    "Paternity Leave": (15, 0), "Adoption Leave": (84, 0),
    "Bereavement Leave": (2, 0), "Child Care Leave": (15, 0),
    "Parent Care Leave": (15, 0), "Medical Escort Leave": (15, 0),
    "Emergency Leave": (6, 0), "Company Leave": (0, 0), "Unpaid Leave": (0, 0),
    "Half Day Leave": (10, 0),
}


def _own_overrides(conn, org_id) -> dict:
    rows = dict(conn.execute(sa.text(
        "SELECT key, value FROM app_settings WHERE organization_id = :o "
        "AND key IN (:plain, :suffixed) AND team_key IS NULL AND user_id IS NULL"),
        {"o": org_id, "plain": "leave_policies",
         "suffixed": f"leave_policies:{org_id}"}).fetchall())
    raw = rows.get(f"leave_policies:{org_id}", rows.get("leave_policies"))
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def upgrade():
    op.create_table(
        "leave_policy_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("policies", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("organization_id", "effective_from",
                            name="uq_leave_policy_versions_org_date"),
    )
    op.create_index("ix_leave_policy_versions_organization_id",
                    "leave_policy_versions", ["organization_id"])
    op.create_index("ix_leave_policy_versions_id", "leave_policy_versions", ["id"])
    op.add_column("leave_requests", sa.Column("leave_hours", sa.Float(), nullable=True))

    conn = op.get_bind()
    for (org_id,) in conn.execute(sa.text("SELECT id FROM organizations")).fetchall():
        policies = {lt: ({"limit": limit, "accrual": accrual} if accrual else {"limit": limit})
                    for lt, (limit, accrual) in _FORMER.items()}
        for lt, own in _own_overrides(conn, org_id).items():
            policies[lt] = {**policies.get(lt, {}), **own}
        conn.execute(sa.text(
            "INSERT INTO leave_policy_versions "
            "(organization_id, effective_from, policies, reason, created_at) "
            "VALUES (:o, :d, :p, :r, CURRENT_TIMESTAMP)"),
            {"o": org_id, "d": FIRST_VERSION, "p": json.dumps(policies, sort_keys=True),
             "r": "Leave policy in force before effective dating (task 4.4)"})


def downgrade():
    # Hand each organization's version in force today back to the settings
    # row the earlier code reads, then drop what this revision added.
    conn = op.get_bind()
    today = date.today()
    latest = {}
    for org_id, day, payload in conn.execute(sa.text(
            "SELECT organization_id, effective_from, policies FROM leave_policy_versions "
            "ORDER BY effective_from")).fetchall():
        if (day if isinstance(day, date) else date.fromisoformat(str(day))) <= today:
            latest[org_id] = payload
    for org_id, payload in latest.items():
        key = f"leave_policies:{org_id}"
        updated = conn.execute(sa.text(
            "UPDATE app_settings SET value = :v WHERE organization_id = :o AND key = :k "
            "AND team_key IS NULL AND user_id IS NULL"),
            {"v": payload, "o": org_id, "k": key}).rowcount
        if not updated:
            conn.execute(sa.text(
                "INSERT INTO app_settings (organization_id, key, value, updated_at) "
                "VALUES (:o, :k, :v, CURRENT_TIMESTAMP)"), {"o": org_id, "k": key, "v": payload})
    op.drop_column("leave_requests", "leave_hours")
    op.drop_index("ix_leave_policy_versions_id", table_name="leave_policy_versions")
    op.drop_index("ix_leave_policy_versions_organization_id", table_name="leave_policy_versions")
    op.drop_table("leave_policy_versions")
