from __future__ import annotations

import tempfile
import unittest
import sqlite3
import stat
from pathlib import Path

from malena.adapters.sqlite_memory import (
    LazySQLiteMemory,
    MigrationRequiredError,
    SQLiteMemory,
)


class SQLiteMemoryTests(unittest.TestCase):
    def test_remember_recall_update_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteMemory(Path(directory) / "memory.db") as memory:
                memory.remember("Mi navegador", "Brave", source="test")
                self.assertEqual(memory.recall("mi navegador"), "Brave")
                self.assertEqual(memory.search("navegador"), [("Mi navegador", "Brave")])
                memory.remember("Mi navegador", "Firefox", source="test")
                self.assertEqual(memory.recall("MI NAVEGADOR"), "Firefox")
                self.assertEqual(memory.history("mi navegador"), ["Brave"])
                self.assertTrue(memory.restore_previous("mi navegador"))
                self.assertEqual(memory.recall("mi navegador"), "Brave")

    def test_missing_memory_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteMemory(Path(directory) / "memory.db") as memory:
                self.assertIsNone(memory.recall("desconocido"))

    def test_search_treats_fts_operators_as_terms_and_bounds_limit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteMemory(Path(directory) / "memory.db") as memory:
                memory.remember("navegador", "Brave", source="test")
                self.assertEqual(memory.search("("), [])
                memory.search("navegador OR")
                for limit in (0, -1, 101, True):
                    with self.subTest(limit=limit), self.assertRaises(ValueError):
                        memory.search("navegador", limit=limit)

    def test_migrates_legacy_database_without_data_loss(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE memories (
                        id INTEGER PRIMARY KEY,
                        key TEXT NOT NULL,
                        normalized_key TEXT NOT NULL UNIQUE,
                        value TEXT NOT NULL,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO memories(
                        key, normalized_key, value, source, created_at, updated_at
                    ) VALUES ('editor', 'editor', 'Helix', 'legacy', 'now', 'now')
                    """
                )
            with SQLiteMemory(path) as memory:
                self.assertEqual(memory.recall("editor"), "Helix")
                self.assertEqual(memory.schema_version, SQLiteMemory.CURRENT_SCHEMA_VERSION)
                self.assertEqual(memory.search("editor"), [("editor", "Helix")])

    def test_rejects_database_from_future_schema(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with sqlite3.connect(path) as connection:
                connection.execute("PRAGMA user_version = 99")
            with self.assertRaises(RuntimeError):
                SQLiteMemory(path)

    def test_persistent_files_are_private(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "private"
            path = data_dir / "memory.db"
            with SQLiteMemory(path):
                self.assertEqual(stat.S_IMODE(data_dir.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


class LazySQLiteMemoryTests(unittest.TestCase):
    def test_empty_reads_and_close_do_not_create_storage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing/data/memory.db"
            with LazySQLiteMemory(path) as memory:
                self.assertIsNone(memory.recall("editor"))
                self.assertEqual(memory.search("editor"), [])
                self.assertEqual(memory.list_all(), [])
                self.assertEqual(memory.history("editor"), [])
                self.assertFalse(memory.restore_previous("editor"))
            self.assertFalse(path.parent.exists())

    def test_first_write_opens_protected_persistent_store(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data/memory.db"
            with LazySQLiteMemory(path) as memory:
                memory.remember("editor", "Helix", source="test")
                self.assertEqual(memory.recall("editor"), "Helix")
                self.assertTrue(path.exists())
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_existing_database_opens_on_first_read(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with SQLiteMemory(path) as memory:
                memory.remember("editor", "Helix", source="test")
            with LazySQLiteMemory(path) as memory:
                self.assertEqual(memory.recall("editor"), "Helix")

    def test_invalid_search_is_rejected_without_creating_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with LazySQLiteMemory(path) as memory:
                with self.assertRaises(ValueError):
                    memory.search("editor", limit=0)
            self.assertFalse(path.exists())

    def test_legacy_read_requires_migration_without_modifying_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE memories (
                        id INTEGER PRIMARY KEY,
                        key TEXT NOT NULL,
                        normalized_key TEXT NOT NULL UNIQUE,
                        value TEXT NOT NULL,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
            with LazySQLiteMemory(path) as memory:
                with self.assertRaises(MigrationRequiredError):
                    memory.recall("editor")
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
                history = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name = 'memory_history'"
                ).fetchone()
                self.assertIsNone(history)
            self.assertFalse(path.with_name("memory.db-wal").exists())
            self.assertFalse(path.with_name("memory.db-shm").exists())

    def test_write_migrates_legacy_database_before_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE memories (
                        id INTEGER PRIMARY KEY,
                        key TEXT NOT NULL,
                        normalized_key TEXT NOT NULL UNIQUE,
                        value TEXT NOT NULL,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
            with LazySQLiteMemory(path) as memory:
                memory.remember("editor", "Helix", source="test")
                self.assertEqual(memory.recall("editor"), "Helix")
            with sqlite3.connect(path) as connection:
                self.assertEqual(
                    connection.execute("PRAGMA user_version").fetchone()[0],
                    SQLiteMemory.CURRENT_SCHEMA_VERSION,
                )

    def test_failed_fts_migration_keeps_version_zero(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.db"
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE memories (
                        id INTEGER PRIMARY KEY,
                        key TEXT NOT NULL,
                        normalized_key TEXT NOT NULL UNIQUE,
                        value TEXT NOT NULL,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute("CREATE TABLE memories_fts(dummy TEXT)")
            with self.assertRaises(sqlite3.OperationalError):
                SQLiteMemory(path)
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
                trigger = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = 'memories_ai'"
                ).fetchone()
                self.assertIsNone(trigger)


if __name__ == "__main__":
    unittest.main()
