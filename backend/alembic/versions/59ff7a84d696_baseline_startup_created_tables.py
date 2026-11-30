"""Baseline: create the tables and columns that only app startup created.

Seventeen model tables and two model columns were only ever created by the
app at startup (``create(checkfirst=True)`` and ``ADD COLUMN IF NOT EXISTS``),
never by a migration. So ``alembic upgrade heads`` could not build an empty
database: f2a1b3c4d5e6 and a1b2c3d4e5f6 ALTER eight of those tables.

* Security center and audit governance (app/workspace/security_center.py,
  app/workspace/audit_governance.py): created in the shape f2a1b3c4d5e6 and
  a1b2c3d4e5f6 expect, i.e. no organization_id yet and the old platform-wide
  unique index on the natural key (the shape their downgrades restore). Those
  two revisions then add organization_id and the per-organization unique
  constraints.
* chatbot_* (Kairos), daily_intelligence_summaries, email_suppressions,
  focus_sessions, refresh_tokens, workflow_transitions: created as the models
  define them. No migration touches them.
* live_statuses.app_version and billing_subscriptions.stripe_customer_id: their
  startup ADD COLUMN blocks in main.py are disabled.

Anything that already exists is skipped. Databases already past f2a1b3c4d5e6,
i.e. every existing deployment, never run this revision.

Revision ID: 59ff7a84d696
Revises: e1f7a2c4d093
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "59ff7a84d696"
down_revision = "e1f7a2c4d093"
branch_labels = None
depends_on = None


def _ts(name):
    return sa.Column(name, sa.DateTime(timezone=True))


def _user(name):
    return sa.Column(name, sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"))


def upgrade() -> None:
    bind = op.get_bind()
    have = set(sa.inspect(bind).get_table_names())

    def create(name, columns, indexes):
        """Integer ``id`` table plus ``ix_<table>_<col>`` indexes ((col, unique) pairs)."""
        if name in have:
            return
        op.create_table(name, sa.Column("id", sa.Integer, primary_key=True), *columns)
        for col, unique in [("id", False), *indexes]:
            op.create_index(f"ix_{name}_{col}", name, [col], unique=unique)

    # ── Security center + audit governance: pre-tenant-isolation shape ──────
    S = sa.String
    create("security_trusted_domains", [
        sa.Column("domain", S(200), nullable=False),
        sa.Column("status", S(20), nullable=False),
        sa.Column("verification_token", S(80)),
        _ts("verified_at"),
        _user("added_by_id"),
        _ts("created_at"),
    ], [("domain", True)])

    create("security_exceptions", [
        sa.Column("control", S(80), nullable=False),
        sa.Column("role_scope", S(80)),
        sa.Column("reason", sa.Text, nullable=False),
        _user("owner_id"),
        _ts("expires_at"),
        sa.Column("status", S(40), nullable=False),
        _ts("last_used_at"),
        _ts("released_at"),
        _user("created_by_id"),
        _ts("created_at"),
    ], [("created_at", False)])

    create("security_break_glass_accounts", [
        sa.Column("name", S(120), nullable=False),
        sa.Column("email", S(200), nullable=False),
        sa.Column("scope", S(200), nullable=False),
        _ts("last_used_at"),
        _ts("last_reviewed_at"),
        _ts("revoked_at"),
        _user("created_by_id"),
        _ts("created_at"),
    ], [("email", True)])

    create("audit_policy_versions", [
        sa.Column("policy_name", S(200), nullable=False),
        sa.Column("policy_type", S(50), nullable=False),
        sa.Column("version", S(20), nullable=False),
        _ts("effective_date"),
        sa.Column("scope", S(200)),
        sa.Column("status", S(40), nullable=False),
        _user("changed_by_id"),
        sa.Column("diff", sa.JSON),
        _ts("created_at"),
    ], [("policy_name", False), ("policy_type", False), ("created_at", False)])

    create("audit_data_exports", [
        sa.Column("export_type", S(80), nullable=False),
        sa.Column("scope", S(200)),
        sa.Column("fmt", S(40), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("status", S(40), nullable=False),
        _user("exported_by_id"),
        sa.Column("ip_address", S(45)),
        _ts("expires_at"),
        _ts("created_at"),
    ], [("created_at", False)])

    create("audit_evidence_packages", [
        sa.Column("package_code", S(40), nullable=False),
        sa.Column("name", S(200), nullable=False),
        sa.Column("purpose", S(80), nullable=False),
        sa.Column("scope", S(300)),
        sa.Column("redaction", S(40), nullable=False),
        sa.Column("status", S(40), nullable=False),
        _user("created_by_id"),
        sa.Column("notes", sa.Text),
        _ts("created_at"),
    ], [("package_code", True), ("created_at", False)])

    create("audit_legal_holds", [
        sa.Column("name", S(200), nullable=False),
        sa.Column("matter_ref", S(80), nullable=False),
        sa.Column("scope", S(300)),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("status", S(40), nullable=False),
        _user("created_by_id"),
        _ts("start_date"),
        _ts("released_at"),
        _ts("created_at"),
    ], [("matter_ref", True), ("created_at", False)])

    create("audit_retention_rules", [
        sa.Column("rule_key", S(80), nullable=False),
        sa.Column("category", S(120), nullable=False),
        sa.Column("retention_period", S(80), nullable=False),
        sa.Column("legal_basis", S(200)),
        sa.Column("deletion_behaviour", S(200)),
        sa.Column("legal_hold_behaviour", S(60), nullable=False),
        _ts("updated_at"),
    ], [("rule_key", True)])

    # ── Startup-only tables, as the models define them ──────────────────────
    if "chatbot_email_rate_limits" not in have:
        op.create_table(
            "chatbot_email_rate_limits",
            sa.Column("key", sa.String(), nullable=False),
            sa.Column("points", sa.Integer(), nullable=False),
            sa.Column("expire", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("key"),
        )

    if "chatbot_unknown_prompts" not in have:
        op.create_table(
            "chatbot_unknown_prompts",
            sa.Column("prompt", sa.String(), nullable=False),
            sa.Column("count", sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint("prompt"),
        )

    if "chatbot_conversations" not in have:
        op.create_table(
            "chatbot_conversations",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("user_email", sa.String(), nullable=True),
            sa.Column("user_name", sa.String(), nullable=True),
            sa.Column("company", sa.String(), nullable=True),
            sa.Column("employee_id", sa.String(), nullable=True),
            sa.Column("title", sa.String(), nullable=True),
            sa.Column("preview", sa.String(), nullable=True),
            sa.Column("message_count", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_email"], ["users.email"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_chatbot_conversations_session_id", "chatbot_conversations", ["session_id"], unique=True)
        op.create_index("ix_chatbot_conversations_user_email", "chatbot_conversations", ["user_email"])

    if "chatbot_messages" not in have:
        op.create_table(
            "chatbot_messages",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("user_email", sa.String(), nullable=True),
            sa.Column("role", sa.String(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("metadata", sa.JSON(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_email"], ["users.email"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_chatbot_messages_session_id", "chatbot_messages", ["session_id"])
        op.create_index("ix_chatbot_messages_user_email", "chatbot_messages", ["user_email"])

    if "email_suppressions" not in have:
        op.create_table(
            "email_suppressions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("suppressed", sa.Boolean(), nullable=False),
            sa.Column("scope", sa.String(length=20), nullable=False),
            sa.Column("source", sa.String(length=30), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_email_suppressions_email", "email_suppressions", ["email"], unique=True)
        op.create_index("ix_email_suppressions_id", "email_suppressions", ["id"])

    if "daily_intelligence_summaries" not in have:
        op.create_table(
            "daily_intelligence_summaries",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("summary_date", sa.DateTime(timezone=True), nullable=False),
            sa.Column("narrative", sa.Text(), nullable=False),
            sa.Column("headline", sa.String(length=255), nullable=True),
            sa.Column("productivity_pct", sa.Float(), nullable=True),
            sa.Column("deep_work_min", sa.Integer(), nullable=True),
            sa.Column("context_switches", sa.Integer(), nullable=True),
            sa.Column("burnout_risk", sa.String(length=16), nullable=True),
            sa.Column("primary_focus", sa.String(length=255), nullable=True),
            sa.Column("generator", sa.String(length=32), nullable=True),
            sa.Column("payload", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_daily_intel_user_date", "daily_intelligence_summaries", ["user_id", "summary_date"], unique=True)
        op.create_index("ix_daily_intelligence_summaries_id", "daily_intelligence_summaries", ["id"])
        op.create_index("ix_daily_intelligence_summaries_summary_date", "daily_intelligence_summaries", ["summary_date"])
        op.create_index("ix_daily_intelligence_summaries_user_id", "daily_intelligence_summaries", ["user_id"])

    if "focus_sessions" not in have:
        op.create_table(
            "focus_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("duration_sec", sa.Integer(), nullable=True),
            sa.Column("primary_domain", sa.String(length=255), nullable=True),
            sa.Column("primary_app", sa.String(length=255), nullable=True),
            sa.Column("category", sa.String(length=32), nullable=True),
            sa.Column("depth_score", sa.Float(), nullable=True),
            sa.Column("tab_switches", sa.Integer(), nullable=True),
            sa.Column("keystrokes", sa.Integer(), nullable=True),
            sa.Column("mouse_clicks", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_focus_sessions_id", "focus_sessions", ["id"])
        op.create_index("ix_focus_sessions_started_at", "focus_sessions", ["started_at"])
        op.create_index("ix_focus_sessions_user_id", "focus_sessions", ["user_id"])
        op.create_index("ix_focus_sessions_user_started", "focus_sessions", ["user_id", "started_at"])

    if "workflow_transitions" not in have:
        op.create_table(
            "workflow_transitions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("transitioned_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("from_kind", sa.String(length=16), nullable=False),
            sa.Column("from_key", sa.String(length=255), nullable=True),
            sa.Column("to_kind", sa.String(length=16), nullable=False),
            sa.Column("to_key", sa.String(length=255), nullable=True),
            sa.Column("gap_sec", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_workflow_transitions_id", "workflow_transitions", ["id"])
        op.create_index("ix_workflow_transitions_transitioned_at", "workflow_transitions", ["transitioned_at"])
        op.create_index("ix_workflow_transitions_user_at", "workflow_transitions", ["user_id", "transitioned_at"])
        op.create_index("ix_workflow_transitions_user_id", "workflow_transitions", ["user_id"])

    if "refresh_tokens" not in have:
        op.create_table(
            "refresh_tokens",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=True),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("family_id", sa.String(length=36), nullable=False),
            sa.Column("remember", sa.Boolean(), nullable=False),
            sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_revoked", sa.Boolean(), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_reason", sa.String(length=64), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["user_sessions.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])
        op.create_index("ix_refresh_tokens_family", "refresh_tokens", ["family_id", "is_revoked"])
        op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
        op.create_index("ix_refresh_tokens_id", "refresh_tokens", ["id"])
        op.create_index("ix_refresh_tokens_is_revoked", "refresh_tokens", ["is_revoked"])
        op.create_index("ix_refresh_tokens_session_id", "refresh_tokens", ["session_id"])
        op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)
        op.create_index("ix_refresh_tokens_user_active", "refresh_tokens", ["user_id", "is_revoked"])
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    # ── Model columns whose startup ADD COLUMN is disabled ──────────────────
    for table, column in (
        ("billing_subscriptions", sa.Column("stripe_customer_id", sa.String(length=120), nullable=True)),
        ("live_statuses", sa.Column("app_version", sa.String(length=32), nullable=True)),
    ):
        if column.name not in {c["name"] for c in sa.inspect(bind).get_columns(table)}:
            op.add_column(table, column)


def downgrade() -> None:
    # ponytail: no-op on purpose. On most databases the app created these
    # tables and columns, not this revision, so dropping them would delete data.
    pass
