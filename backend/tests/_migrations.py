"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 104            # files in alembic/versions
EXPECTED_HEAD_REVISION = "8b6c7d8e9f0a"   # the single head
