"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 100            # files in alembic/versions
EXPECTED_HEAD_REVISION = "4c1d2e3f5a6b"   # the single head
