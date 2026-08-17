from __future__ import annotations

import os
import re
import sqlite3
import unicodedata
from datetime import UTC, datetime
from pathlib import Path


class SQLiteMemory:
    CURRENT_SCHEMA_VERSION = 2

    def __init__(self, path: Path, *, read_only: bool = False) -> None:
        self._path = path
        self._persistent = str(path) != ":memory:"
        self._read_only = read_only
        if read_only and not self._persistent:
            raise ValueError("read_only requires a persistent database path")
        if self._persistent and not read_only:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(path.parent, 0o700)
        if read_only:
            uri = f"{path.resolve().as_uri()}?mode=ro"
            self._connection = sqlite3.connect(uri, uri=True, timeout=5)
        else:
            self._connection = sqlite3.connect(str(path), timeout=5)
        try:
            self._secure_files()
            self._connection.execute("PRAGMA busy_timeout = 5000")
            self._connection.execute("PRAGMA foreign_keys = ON")
            if read_only:
                self._connection.execute("PRAGMA query_only = ON")
                version = self.schema_version
                if version < self.CURRENT_SCHEMA_VERSION:
                    raise MigrationRequiredError(
                        f"La base usa schema {version} y requiere migracion explicita"
                    )
                if version > self.CURRENT_SCHEMA_VERSION:
                    raise RuntimeError(
                        f"La base usa schema {version}; esta version admite hasta "
                        f"{self.CURRENT_SCHEMA_VERSION}"
                    )
            else:
                self._connection.execute("PRAGMA journal_mode = WAL")
                self._migrate()
            self._secure_files()
        except Exception:
            self._connection.close()
            raise

    def close(self) -> None:
        self._secure_files()
        self._connection.close()
        self._secure_files()

    def __enter__(self) -> "SQLiteMemory":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @property
    def schema_version(self) -> int:
        return int(self._connection.execute("PRAGMA user_version").fetchone()[0])

    def remember(self, key: str, value: str, *, source: str) -> None:
        if self._read_only:
            raise RuntimeError("La conexion de memoria es de solo lectura")
        clean_key = self._required_text(key, "key")
        clean_value = self._required_text(value, "value")
        clean_source = self._required_text(source, "source")
        normalized_key = self._normalize_key(clean_key)
        now = datetime.now(UTC).isoformat()
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO memory_history(
                    memory_id, key, normalized_key, value, source, recorded_at
                )
                SELECT id, key, normalized_key, value, source, ?
                FROM memories
                WHERE normalized_key = ?
                """,
                (now, normalized_key),
            )
            self._connection.execute(
                """
                INSERT INTO memories(key, normalized_key, value, source, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(normalized_key) DO UPDATE SET
                    key = excluded.key,
                    value = excluded.value,
                    source = excluded.source,
                    updated_at = excluded.updated_at
                """,
                (clean_key, normalized_key, clean_value, clean_source, now, now),
            )
        self._secure_files()

    def recall(self, key: str) -> str | None:
        row = self._connection.execute(
            "SELECT value FROM memories WHERE normalized_key = ?",
            (self._normalize_key(key),),
        ).fetchone()
        return None if row is None else str(row[0])

    def history(self, key: str) -> list[str]:
        rows = self._connection.execute(
            """
            SELECT value
            FROM memory_history
            WHERE normalized_key = ?
            ORDER BY id DESC
            """,
            (self._normalize_key(key),),
        ).fetchall()
        return [str(row[0]) for row in rows]

    def restore_previous(self, key: str) -> bool:
        if self._read_only:
            raise RuntimeError("La conexion de memoria es de solo lectura")
        row = self._connection.execute(
            """
            SELECT key, value
            FROM memory_history
            WHERE normalized_key = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (self._normalize_key(key),),
        ).fetchone()
        if row is None:
            return False
        self.remember(str(row[0]), str(row[1]), source="restore")
        return True

    def search(self, query: str, *, limit: int = 10) -> list[tuple[str, str]]:
        fts_query = self._search_query(query, limit)
        if fts_query is None:
            return []
        rows = self._connection.execute(
            """
            SELECT m.key, m.value
            FROM memories_fts f
            JOIN memories m ON m.id = f.rowid
            WHERE memories_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (fts_query, limit),
        ).fetchall()
        return [(str(key), str(value)) for key, value in rows]

    @staticmethod
    def _search_query(query: str, limit: int) -> str | None:
        if not isinstance(query, str):
            raise TypeError("query debe ser texto")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("limit debe estar entre 1 y 100")
        terms = re.findall(r"\w+", unicodedata.normalize("NFKC", query).casefold())
        if not terms:
            return None
        return " AND ".join(f'"{term}"' for term in terms)

    def list_all(self) -> list[tuple[str, str]]:
        rows = self._connection.execute(
            "SELECT key, value FROM memories ORDER BY updated_at DESC"
        ).fetchall()
        return [(str(key), str(value)) for key, value in rows]

    def _migrate(self) -> None:
        version = int(self._connection.execute("PRAGMA user_version").fetchone()[0])
        if version > self.CURRENT_SCHEMA_VERSION:
            raise RuntimeError(
                f"La base usa schema {version}; esta version admite hasta "
                f"{self.CURRENT_SCHEMA_VERSION}"
            )
        if version == 0:
            existing = self._connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'memories'"
            ).fetchone()
            if existing is not None:
                columns = {
                    str(row[1])
                    for row in self._connection.execute("PRAGMA table_info(memories)").fetchall()
                }
                required = {
                    "id",
                    "key",
                    "normalized_key",
                    "value",
                    "source",
                    "created_at",
                    "updated_at",
                }
                if not required <= columns:
                    raise RuntimeError("Schema legacy de memories no reconocido")
        if version in {0, 1}:
            self._migration_1()
            self._migration_2()

    def _migration_1(self) -> None:
        try:
            self._connection.executescript(
                """
                BEGIN IMMEDIATE;

                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY,
                    key TEXT NOT NULL,
                    normalized_key TEXT NOT NULL UNIQUE,
                    value TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    key,
                    value,
                    content='memories',
                    content_rowid='id'
                );

                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(rowid, key, value)
                    VALUES (new.id, new.key, new.value);
                END;

                CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, key, value)
                    VALUES ('delete', old.id, old.key, old.value);
                END;

                CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, key, value)
                    VALUES ('delete', old.id, old.key, old.value);
                    INSERT INTO memories_fts(rowid, key, value)
                    VALUES (new.id, new.key, new.value);
                END;

                INSERT INTO memories_fts(memories_fts) VALUES ('rebuild');

                PRAGMA user_version = 1;
                COMMIT;
                """
            )
        except Exception:
            if self._connection.in_transaction:
                self._connection.execute("ROLLBACK")
            raise

    def _migration_2(self) -> None:
        try:
            self._connection.executescript(
                """
                BEGIN IMMEDIATE;

                CREATE TABLE IF NOT EXISTS memory_history (
                    id INTEGER PRIMARY KEY,
                    memory_id INTEGER NOT NULL,
                    key TEXT NOT NULL,
                    normalized_key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    source TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS memory_history_key_idx
                ON memory_history(normalized_key, id DESC);

                PRAGMA user_version = 2;
                COMMIT;
                """
            )
        except Exception:
            if self._connection.in_transaction:
                self._connection.execute("ROLLBACK")
            raise

    def _secure_files(self) -> None:
        if not self._persistent or self._read_only:
            return
        for path in (
            self._path,
            self._path.with_name(f"{self._path.name}-wal"),
            self._path.with_name(f"{self._path.name}-shm"),
        ):
            if path.exists():
                os.chmod(path, 0o600)

    @classmethod
    def _normalize_key(cls, key: str) -> str:
        return " ".join(cls._required_text(key, "key").casefold().split())

    @staticmethod
    def _required_text(value: object, name: str) -> str:
        if not isinstance(value, str):
            raise TypeError(f"{name} debe ser texto")
        cleaned = unicodedata.normalize("NFKC", value).strip()
        if not cleaned:
            raise ValueError(f"{name} no puede estar vacio")
        return cleaned


class LazySQLiteMemory:
    """MemoryStore that leaves disk untouched until persistence is necessary."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._delegate: SQLiteMemory | None = None
        self._delegate_read_only = False

    def close(self) -> None:
        if self._delegate is not None:
            self._delegate.close()
            self._delegate = None
            self._delegate_read_only = False

    def __enter__(self) -> "LazySQLiteMemory":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def remember(self, key: str, value: str, *, source: str) -> None:
        self._open_write().remember(key, value, source=source)

    def recall(self, key: str) -> str | None:
        SQLiteMemory._normalize_key(key)
        if not self._path.exists():
            return None
        return self._open_read().recall(key)

    def search(self, query: str, *, limit: int = 10) -> list[tuple[str, str]]:
        SQLiteMemory._search_query(query, limit)
        if not self._path.exists():
            return []
        return self._open_read().search(query, limit=limit)

    def list_all(self) -> list[tuple[str, str]]:
        if not self._path.exists():
            return []
        return self._open_read().list_all()

    def history(self, key: str) -> list[str]:
        SQLiteMemory._normalize_key(key)
        if not self._path.exists():
            return []
        return self._open_read().history(key)

    def restore_previous(self, key: str) -> bool:
        SQLiteMemory._normalize_key(key)
        if not self._path.exists():
            return False
        return self._open_write().restore_previous(key)

    def _open_read(self) -> SQLiteMemory:
        if self._delegate is None:
            self._delegate = SQLiteMemory(self._path, read_only=True)
            self._delegate_read_only = True
        return self._delegate

    def _open_write(self) -> SQLiteMemory:
        if self._delegate is not None and self._delegate_read_only:
            self._delegate.close()
            self._delegate = None
            self._delegate_read_only = False
        if self._delegate is None:
            self._delegate = SQLiteMemory(self._path)
        return self._delegate


class MigrationRequiredError(RuntimeError):
    pass
