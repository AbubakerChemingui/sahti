"""SQLite persistence for the course demo (design ADR-13): portable SQL only, one data-access module."""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
    language TEXT NOT NULL, consent_at TEXT, disclaimer_at TEXT, audit_key TEXT NOT NULL, created_at TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'USER');
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, relation TEXT NOT NULL, data_enc TEXT NOT NULL,
    version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS consultations (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, profile_id TEXT NOT NULL, status TEXT NOT NULL,
    result_type TEXT, started_at TEXT NOT NULL, completed_at TEXT, state_enc TEXT NOT NULL, version INTEGER NOT NULL,
    expiry_notified INTEGER NOT NULL DEFAULT 0);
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
# Columns added after the first release: (table, column, definition). A database created before them
# gets them with ALTER TABLE at start-up (no migration tool in the course MVP).
MIGRATIONS = (
    ("users", "role", "TEXT NOT NULL DEFAULT 'USER'"),          # SEC-03: USER | ADMIN
    ("audit_events", "actor_type", "TEXT"),                     # SRS §8.1 AuditEvent: USER | ADMIN | SYSTEM
    ("audit_events", "entity_type", "TEXT"),
    ("audit_events", "entity_ref", "TEXT"),
)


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


class Database:
    def __init__(self, url: str):
        path = url.replace("sqlite:///", "", 1) if url.startswith("sqlite:///") else url
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            for table, column, definition in MIGRATIONS:
                try:  # portable column check (ADR-13: no database-specific SQL such as PRAGMA)
                    self._conn.execute(f"SELECT {column} FROM {table} LIMIT 0")
                except sqlite3.OperationalError:
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            self._conn.commit()

    @contextmanager
    def transaction(self):
        """One atomic unit (DR-05: the activation and its audit event are written together)."""
        with self._lock:
            try:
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
