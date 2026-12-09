"""Migration validation for 59ff7a84d696 (baseline for startup-created tables).

Runs the revision's upgrade() against a throwaway SQLite DB, never the real
DATABASE_URL, the same way test_migration_commercial_tables.py does:

  - creates the 17 tables and the 2 columns that only app startup used to create
  - a second run is a no-op (everything already exists)
  - every column it creates is on the model; organization_id is left to
    f2a1b3c4d5e6 / a1b2c3d4e5f6 on the eight security/audit tables
  - it sits between e1f7a2c4d093 and f2a1b3c4d5e6

The whole chain is PostgreSQL-only, so the empty-database build itself
(``alembic upgrade heads``) is not run here.
"""
import importlib.util
import pathlib

import sqlalchemy as sa
from alembic.config import Config
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

import app.kairos.models                # noqa: F401  chatbot_* models
import app.workspace.audit_governance   # noqa: F401
import app.workspace.security_center    # noqa: F401
import database.models                  # noqa: F401
from database.database import Base

_BACKEND = pathlib.Path(__file__).resolve().parent.parent
_MIG = _BACKEND / "alembic" / "versions" / "59ff7a84d696_baseline_startup_created_tables.py"

PRE_TENANT = {
    "security_trusted_domains", "security_exceptions", "security_break_glass_accounts",
    "audit_policy_versions", "audit_data_exports", "audit_evidence_packages",
    "audit_legal_holds", "audit_retention_rules",
}
STARTUP_ONLY = {
    "chatbot_conversations", "chatbot_messages", "chatbot_unknown_prompts",
    "chatbot_email_rate_limits", "daily_intelligence_summaries", "email_suppressions",
    "focus_sessions", "refresh_tokens", "workflow_transitions",
}
COLUMNS = {("live_statuses", "app_version"), ("billing_subscriptions", "stripe_customer_id")}


def _load_migration():
    spec = importlib.util.spec_from_file_location("mig_59ff", _MIG)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_upgrade_creates_tables_and_columns_and_reruns_as_a_noop():
    mig = _load_migration()
    eng = sa.create_engine("sqlite:///:memory:")
    with eng.begin() as conn:
        # The two tables that receive a column. SQLite does not need FK parents.
        conn.execute(sa.text("CREATE TABLE live_statuses (id INTEGER PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE billing_subscriptions (id INTEGER PRIMARY KEY)"))
        mig.op = Operations(MigrationContext.configure(connection=conn))

        mig.upgrade()
        mig.upgrade()   # everything exists now: must not raise or duplicate

        insp = sa.inspect(conn)
        assert PRE_TENANT | STARTUP_ONLY <= set(insp.get_table_names())
        for table, column in COLUMNS:
            assert [c["name"] for c in insp.get_columns(table)].count(column) == 1, table
        for table in PRE_TENANT | STARTUP_ONLY:
            if table not in Base.metadata.tables:
                continue    # dropped later by be1e3ea752ce (task 2.1)
            created = {c["name"] for c in insp.get_columns(table)}
            model = {c.name for c in Base.metadata.tables[table].columns}
            assert created <= model, f"{table}: not on the model: {sorted(created - model)}"
            if table in PRE_TENANT:
                assert "organization_id" not in created, table


def test_sits_between_e1f7_and_f2a1():
    cfg = Config(str(_BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(_BACKEND / "alembic"))
    sd = ScriptDirectory.from_config(cfg)
    assert sd.get_revision("59ff7a84d696").down_revision == "e1f7a2c4d093"
    assert sd.get_revision("f2a1b3c4d5e6").down_revision == "59ff7a84d696"
