"""Use an ignored local database file for the test suite."""

import os

os.environ.setdefault("DATABASE_PATH", "test_arena.db")
