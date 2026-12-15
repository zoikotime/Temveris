"""The Alembic pins shared by every migration-guard test.

A task that adds or removes a migration updates these values in the same
commit. No test file keeps its own copy.
"""

EXPECTED_MIGRATION_COUNT = 106            # files in alembic/versions
EXPECTED_HEAD_REVISION = "ad5e1f0b2c31"   # the single head
