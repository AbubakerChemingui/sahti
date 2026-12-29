"""What makes a stored value unreadable without the key (NFR-07, SEC-06, SEC-07, ADR 0014).

The key (SAHTI_FIELD_ENCRYPTION_KEY) is never in the database. One key per use is derived from it:

* records (emails, profiles, consultations, kept replies): AES-256-GCM with a random 96-bit nonce per record. The
  record's place (table, id, owner) is authenticated with it, so a record copied to another row does not open;
* lookups (an email, a reset code, a request sent again): HMAC-SHA-256. The same value always gives the same hash, and
  without the key nobody can try values one after the other, which a plain hash of a short answer allows;
* log lines: the same, cut to 12 characters, with a key of its own.

What a stolen copy of the database still shows: how many accounts, profiles and consultations there are, which belong
to one account, their dates, the language, and whether a consultation is open.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.db import TABLES, Database

_FORMAT = "v2:"


def tidy_email(email: str) -> str:
    """The one way an email is written before it is compared, stored or written to (§8.5)."""
    return email.strip().lower()


class Vault:
    def __init__(self, secret: str):
        def key_for(use: str) -> bytes:
            return hmac.new(secret.encode(), f"sahti/2/{use}".encode(), hashlib.sha256).digest()
        self._records, self._lookups, self._logs = AESGCM(key_for("records")), key_for("lookups"), key_for("logs")
        self._first_format = AESGCM(hashlib.sha256(secret.encode()).digest())   # records written before 2026-12-27

    # -------------------------------------------------------------- records
    def seal(self, value, *place: str) -> str:
        nonce, text = secrets.token_bytes(12), json.dumps(value, ensure_ascii=False).encode()
        return _FORMAT + base64.b64encode(nonce + self._records.encrypt(nonce, text, json.dumps(place).encode())).decode()

    def open(self, blob: str, *place: str):
        """The value, or InvalidTag: another key, a changed record, or a record of another place."""
        if not blob.startswith(_FORMAT):
            raise InvalidTag
        raw = base64.b64decode(blob[len(_FORMAT):])
        return json.loads(self._records.decrypt(raw[:12], raw[12:], json.dumps(place).encode()))

    def open_any_format(self, blob: str, *place: str):
        """`open`, and the first format too, which does not know its place: only `unlock` may read it."""
        if blob.startswith(_FORMAT):
            return self.open(blob, *place)
        raw = base64.b64decode(blob)
        return json.loads(self._first_format.decrypt(raw[:12], raw[12:], None))

    # -------------------------------------------------------------- hashes that need the key
    def lookup(self, use: str, *values: str) -> str:
        return hmac.new(self._lookups, json.dumps([use, *values]).encode(), hashlib.sha256).hexdigest()

    def email_key(self, email: str) -> str:
        """What the account is found by. The email itself is sealed next to it."""
        return self.lookup("email", tidy_email(email))

    def log_hash(self, value: str) -> str:
        """An id in a log line (§14.4: consultationHash): it cannot be matched with the row in a stolen database."""
        return hmac.new(self._logs, value.encode(), hashlib.sha256).hexdigest()[:12]


def unlock(db: Database, secret: str, former: tuple = ()) -> Vault:
    """The vault of this database, checked against it before the server answers anything.

    With another key the server must not start: it would answer every signed-in user with an error, and new accounts
    would be sealed with a key that does not open the old ones. `former` are keys that may still be in use: the one
    being replaced (SAHTI_FIELD_ENCRYPTION_KEY_OLD) or the demo key of a database made before 2026-12-27. When one of
    them opens the database, every record is sealed again with `secret`, all of them or none.
    """
    vault = Vault(secret)
    with db.transaction(alone=True) as tx:   # alone: a second server process waits here, then finds the work done
        first_format = tx.has_column("users", "email")
        if not first_format:
            row = tx.one("SELECT id, email_enc FROM users LIMIT 1")
            if row is None or _opens(vault, row["email_enc"], "users", row["id"]):
                return vault
        _seal_again(tx, vault, [vault, *(Vault(s) for s in former if s and s != secret)], first_format)
    db.compact()   # the pages that held the old records are dropped from the file
    return vault


def _opens(vault: Vault, blob: str, *place: str) -> bool:
    try:
        vault.open(blob, *place)
        return True
    except InvalidTag:
        return False


def _seal_again(tx, vault: Vault, readers: list, first_format: bool) -> None:
    def read(blob: str, *place: str):
        for reader in readers:
            try:
                return reader.open_any_format(blob, *place)
            except InvalidTag:
                continue
        raise RuntimeError("the encryption key does not open this database (SAHTI_FIELD_ENCRYPTION_KEY, or the .key "
                           "file next to the database): put the former key back, or start with another database")

    accounts, consultations = tx.all("SELECT * FROM users"), tx.all("SELECT * FROM consultations")
    if first_format:   # the readable columns go: SQLite cannot drop a UNIQUE one, so both tables are made again
        for table in ("users", "consultations"):
            tx.execute(f"DROP TABLE {table}")
            tx.execute(f"CREATE TABLE {table} {TABLES[table]}")
    else:
        tx.execute("DELETE FROM users")
        tx.execute("DELETE FROM consultations")
    for row in accounts:
        email = row["email"] if first_format else read(row["email_enc"], "users", row["id"])
        _insert(tx, "users", {**_kept(row, "email", "email_key", "email_enc"), "email_key": vault.email_key(email),
                              "email_enc": vault.seal(email, "users", row["id"])})
    for row in consultations:
        state = read(row["state_enc"], "consultations", row["id"], row["user_id"])
        _insert(tx, "consultations", {
            **_kept(row, "result_type"), "state_enc": vault.seal(state, "consultations", row["id"], row["user_id"]),
            "status": row["status"] if row["status"] in ("IN_PROGRESS", "ABANDONED") else "DONE"})
    for row in tx.all("SELECT * FROM profiles"):
        data = read(row["data_enc"], "profiles", row["id"], row["user_id"])
        tx.execute("UPDATE profiles SET data_enc = ? WHERE id = ?",
                   (vault.seal(data, "profiles", row["id"], row["user_id"]), row["id"]))
    tx.execute("DELETE FROM idempotency_keys")   # replies kept 24 hours for a request sent again, and codes kept
    tx.execute("DELETE FROM password_resets")    # 15 minutes: both are found by a hash made with the former key


def _kept(row, *left_out: str) -> dict:
    return {name: value for name, value in dict(row).items() if name not in left_out}


def _insert(tx, table: str, values: dict) -> None:
    tx.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
               tuple(values.values()))
