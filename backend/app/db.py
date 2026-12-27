"""SQLite persistence for the course demo (design ADR-13): portable SQL only, one data-access module."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager, suppress
from pathlib import Path

# Columns named *_enc are sealed and *_key or *_hash are hashes made with a key that is not here (app/vault.py).
# These two are apart because `vault.unlock` makes them again when it seals a database of before 2026-12-27.
TABLES = {
    "users": """(
    id TEXT PRIMARY KEY, email_key TEXT UNIQUE NOT NULL, email_enc TEXT NOT NULL, password_hash TEXT NOT NULL,
    language TEXT NOT NULL, consent_at TEXT, disclaimer_at TEXT, audit_key TEXT NOT NULL, created_at TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'USER', disclaimer_version TEXT)""",
    # status: IN_PROGRESS, ABANDONED or DONE. How it ended, which says something about the person, is in state_enc.
    "consultations": """(
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, profile_id TEXT NOT NULL, status TEXT NOT NULL,
    started_at TEXT NOT NULL, completed_at TEXT, state_enc TEXT NOT NULL, version INTEGER NOT NULL,
    expiry_notified INTEGER NOT NULL DEFAULT 0)""",
}
SCHEMA = "".join(f"CREATE TABLE IF NOT EXISTS {name} {columns};\n" for name, columns in TABLES.items()) + """
DROP TABLE IF EXISTS sessions;
CREATE TABLE IF NOT EXISTS password_resets (
    email_key TEXT PRIMARY KEY, code_hash TEXT NOT NULL, expires_at TEXT NOT NULL, tries INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS refresh_tokens (
    token_hash TEXT PRIMARY KEY, session_id TEXT NOT NULL, user_id TEXT NOT NULL, expires_at TEXT NOT NULL,
    used_at TEXT);
CREATE INDEX IF NOT EXISTS refresh_tokens_session ON refresh_tokens (session_id);
CREATE TABLE IF NOT EXISTS login_failures (account_hash TEXT NOT NULL, failed_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS login_failures_account ON login_failures (account_hash);
CREATE TABLE IF NOT EXISTS login_locks (account_hash TEXT PRIMARY KEY, locked_until TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rate_counters (
    bucket TEXT PRIMARY KEY, window_end TEXT NOT NULL, hits INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, relation TEXT NOT NULL, data_enc TEXT NOT NULL,
    version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS idempotency_keys (
    consultation_id TEXT NOT NULL, idem_key TEXT NOT NULL, request_hash TEXT NOT NULL, response_enc TEXT NOT NULL,
    created_at TEXT NOT NULL, PRIMARY KEY (consultation_id, idem_key));
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, actor_hash TEXT, action TEXT NOT NULL, summary TEXT, created_at TEXT NOT NULL,
    actor_type TEXT, entity_type TEXT, entity_ref TEXT);
CREATE TABLE IF NOT EXISTS clinical_versions (
    version INTEGER PRIMARY KEY AUTOINCREMENT, import_id TEXT UNIQUE NOT NULL, status TEXT NOT NULL,
    review_status TEXT, reviewer_name TEXT, content_hash TEXT NOT NULL, bank_hash TEXT,
    errors TEXT NOT NULL, diff TEXT NOT NULL, imported_by TEXT, imported_at TEXT NOT NULL, activated_at TEXT);
CREATE TABLE IF NOT EXISTS clinical_files (
    version INTEGER NOT NULL, name TEXT NOT NULL, content BLOB NOT NULL, PRIMARY KEY (version, name));
"""
# Columns added after the first release: (table, column, definition[, backfill SQL]). A database created before
# them gets them with ALTER TABLE at start-up (no migration tool in the course MVP). The backfill runs once, right
# after the column is added.
MIGRATIONS = (
    ("users", "role", "TEXT NOT NULL DEFAULT 'USER'"),          # SEC-03: USER | ADMIN
    ("audit_events", "actor_type", "TEXT"),                     # SRS §8.1 AuditEvent: USER | ADMIN | SYSTEM
    ("audit_events", "entity_type", "TEXT"),
    ("audit_events", "entity_ref", "TEXT"),
    # FR-05 / API-08: the version acknowledged. Before this column only a timestamp was kept, and d-1 was the only
    # version there had been, so every account that acknowledged the disclaimer acknowledged d-1.
    ("users", "disclaimer_version", "TEXT",
     "UPDATE users SET disclaimer_version = 'd-1' WHERE disclaimer_at IS NOT NULL"),
)


# Raised when a row breaks a UNIQUE rule: two requests wrote the same thing at the same moment.
Conflict = sqlite3.IntegrityError


class Transaction:
    """Statements run inside Database.transaction(): committed together or not at all."""

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        return self._conn.execute(sql, params)

    def one(self, sql: str, params: tuple = ()):
        return self._conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()) -> list:
        return self._conn.execute(sql, params).fetchall()

    def has_column(self, table: str, column: str) -> bool:
        """A portable check (ADR-13: no database-specific SQL such as PRAGMA)."""
        try:
            self._conn.execute(f"SELECT {column} FROM {table} LIMIT 0")
            return True
        except sqlite3.OperationalError:
            return False


def file_of(url: str) -> Path | None:
    """The file of a SQLite address, or None for a database in memory."""
    path = url.replace("sqlite:///", "", 1) if url.startswith("sqlite:///") else url
    return None if path == ":memory:" else Path(path)


def _private(path: Path) -> None:
    """Only the computer account that runs the server can open the file. SQLite gives its journal the same rights.
    Windows has no such modes: there the rights of the folder apply."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        os.close(os.open(path, os.O_RDWR | os.O_CREAT, 0o600))
        with suppress(PermissionError):   # a file of another account, which that account must close itself
            path.chmod(0o600)


class Database:
    def __init__(self, url: str):
        path = file_of(url)
        if path is not None:
            _private(path)
        self._conn = sqlite3.connect(path or ":memory:", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            # SQLite only: what is deleted is overwritten in the file, not just marked as free (FR-04, AC-03).
            self._conn.execute("PRAGMA secure_delete = ON")
            self._conn.executescript(SCHEMA)
            tables = Transaction(self._conn)
            for table, column, definition, *backfill in MIGRATIONS:
                if not tables.has_column(table, column):
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                    for sql in backfill:
                        self._conn.execute(sql)
            self._conn.commit()

    def compact(self) -> None:
        """Write the file again without its free pages, which can hold what was deleted before `secure_delete`."""
        with self._lock:
            self._conn.execute("VACUUM")

    @contextmanager
    def transaction(self, alone: bool = False):
        """One atomic unit (DR-05: the activation and its audit event are written together). `alone`: no other process
        writes between its first read and its end, and changes of the tables are part of it too."""
        with self._lock:
            try:
                if alone:
                    self._conn.execute("BEGIN IMMEDIATE")
                yield Transaction(self._conn)
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise

    def execute(self, sql: str, params: tuple = ()) -> None:
        with self._lock:
            self._conn.execute(sql, params)
            self._conn.commit()

    def one(self, sql: str, params: tuple = ()):
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()) -> list:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()
