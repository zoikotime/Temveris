"""Drop application, window-title and URL history

Phase 7 task 2.1 (handoff X1-X3, X5). Temveris no longer collects window
titles, application names or browsing history, and no longer classifies apps
or sites as productive. This removes the tables and columns that held them so
the data cannot be read back by any route. Tables or columns already absent
(a partially migrated database) are skipped.

Revision ID: be1e3ea752ce
Revises: dcf913270bb8
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa

revision = "be1e3ea752ce"
down_revision = "dcf913270bb8"
branch_labels = None
depends_on = None

_TABLES = (
    "browser_activities",
    "app_sessions",
    "domain_categories",
    "app_categories",
    "focus_sessions",
    "workflow_transitions",
    "daily_intelligence_summaries",
)

_COLUMNS = {
    "activities": ("app_name", "window_title"),
    "live_statuses": ("app_name", "window_title", "url", "domain", "tab_title",
                      "favicon_url", "browser", "is_idle", "tab_since"),
    "activity_windows": ("app_name", "app_engagement_score"),
}


def upgrade():
    insp = sa.inspect(op.get_bind())
    tables = set(insp.get_table_names())
    for t in _TABLES:
        if t in tables:
            op.drop_table(t)
    for t, cols in _COLUMNS.items():
        if t not in tables:
            continue
        have = {c["name"] for c in insp.get_columns(t)}
        for c in cols:
            if c in have:
                op.drop_column(t, c)


def downgrade():
    # ponytail: one-way. The dropped history must not come back.
    pass
