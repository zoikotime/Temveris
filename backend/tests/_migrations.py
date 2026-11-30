"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 95             # files in alembic/versions
EXPECTED_HEAD_REVISION = "b5f2a8c47d93"   # the single head
