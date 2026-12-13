"""Rate limits and the login lockout (SRS §9.1, SEC-02, SEC-09, TC-SEC-07).

The counters live in the database, not in memory, so every server process sees the same counts (the same
reason the admin import limit is counted from the audit log). Keys are hashes, never emails or user ids.

* Rate limits use a fixed window per key: the first request opens a window of N seconds and at most `limit`
  requests are accepted in it. A burst at a window edge can reach twice the limit; for the [Proposed] §9.1
  values that is accepted (ADR 0006).
* The lockout counts failed logins per email over a sliding 15 minutes: the 5th failure locks the email for
  15 minutes (SEC-02 [Proposed]). Unknown emails are counted the same way, so a lockout does not reveal
  whether an account exists.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

LOGIN_FAILURES, LOGIN_WINDOW, LOGIN_LOCK = 5, timedelta(minutes=15), timedelta(minutes=15)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def seconds_until(end: datetime, now: datetime) -> int:
    """Retry-After value: whole seconds, at least 1."""
    return max(1, math.ceil((end - now).total_seconds()))


def hit(db, bucket: str, limit: int, window_seconds: int, now: datetime) -> int:
    """Count one request for `bucket`. Returns 0 when it is allowed, else the seconds to wait (Retry-After)."""
    now_iso = _iso(now)
    with db.transaction() as tx:
        # One statement opens the window or adds to it, so two processes cannot both open it (SQLite ≥ 3.24 and
        # PostgreSQL both accept ON CONFLICT … DO UPDATE; ADR-13).
        tx.execute("INSERT INTO rate_counters (bucket, window_end, hits) VALUES (?, ?, 1) "
                   "ON CONFLICT (bucket) DO UPDATE SET "
                   "hits = CASE WHEN rate_counters.window_end <= ? THEN 1 ELSE rate_counters.hits + 1 END, "
                   "window_end = CASE WHEN rate_counters.window_end <= ? THEN excluded.window_end "
                   "ELSE rate_counters.window_end END",
                   (bucket, _iso(now + timedelta(seconds=window_seconds)), now_iso, now_iso))
        row = tx.one("SELECT window_end, hits FROM rate_counters WHERE bucket = ?", (bucket,))
        if row["hits"] == 1:   # a new window: drop the windows that are over, so the table stays small
            tx.execute("DELETE FROM rate_counters WHERE window_end <= ?", (now_iso,))
    if row["hits"] <= limit:
        return 0
    return seconds_until(datetime.fromisoformat(row["window_end"]), now)


def locked_for(db, account: str, now: datetime) -> int:
    """Seconds left on the lockout of this email hash, or 0."""
    row = db.one("SELECT locked_until FROM login_locks WHERE account_hash = ?", (account,))
    if row is None or row["locked_until"] <= _iso(now):
        return 0
    return seconds_until(datetime.fromisoformat(row["locked_until"]), now)


def record_failure(db, account: str, now: datetime) -> bool:
    """Count a failed login. Returns True when this failure locks the email."""
    with db.transaction() as tx:
        tx.execute("DELETE FROM login_failures WHERE failed_at <= ?", (_iso(now - LOGIN_WINDOW),))
        tx.execute("INSERT INTO login_failures (account_hash, failed_at) VALUES (?, ?)", (account, _iso(now)))
        count = tx.one("SELECT COUNT(*) AS n FROM login_failures WHERE account_hash = ?", (account,))["n"]
        if count < LOGIN_FAILURES:
            return False
        tx.execute("DELETE FROM login_failures WHERE account_hash = ?", (account,))
        tx.execute("INSERT INTO login_locks (account_hash, locked_until) VALUES (?, ?) "
                   "ON CONFLICT (account_hash) DO UPDATE SET locked_until = excluded.locked_until",
                   (account, _iso(now + LOGIN_LOCK)))
        return True


def forget(db, account: str) -> None:
    """A successful login (or the account's deletion) clears the failures and any lockout of the email."""
    with db.transaction() as tx:
        tx.execute("DELETE FROM login_failures WHERE account_hash = ?", (account,))
        tx.execute("DELETE FROM login_locks WHERE account_hash = ?", (account,))
