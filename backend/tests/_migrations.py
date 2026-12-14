"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 103            # files in alembic/versions
EXPECTED_HEAD_REVISION = "7f4a5b6c8d9e"   # the single head
