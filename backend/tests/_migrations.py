"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 102            # files in alembic/versions
EXPECTED_HEAD_REVISION = "6e3f4a5b7c8d"   # the single head
