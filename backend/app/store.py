"""Profiles and consultations in the database: read with their owner checked, written with their version checked.

A row of another user is "not found" (NFR-08, SEC-04). Two requests at the same moment cannot both change a consultation:
`commit` says that it lost, and the caller reads again.
"""
from __future__ import annotations

from datetime import timedelta

from app import audit, clock, observability
from app.errors import fail
from app.events import events_safely
from app.state import Api

EXPIRY_HOURS = 24
UNFINISHED_DAYS = 30                  # an unfinished consultation is deleted 30 days after it expired (§8.6)
IDEMPOTENCY_HOURS = 24                # stored replies kept for retries (§14.3); a consultation expires after 24 h


def load_profile_version(api: Api, user, profile_id: str) -> tuple[dict, int]:
    row = api.db.one("SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user["id"]))
    if row is None:
        fail("E-CONS-004", 404, "profile not found")
    return api.open_profile(row), row["version"]


def load_profile(api: Api, user, profile_id: str) -> dict:
    return load_profile_version(api, user, profile_id)[0]


def known_names(api: Api, user) -> list:
    rows = api.db.all("SELECT * FROM profiles WHERE user_id = ?", (user["id"],))
    return [api.open_profile(r)["fullName"] for r in rows]


def oldest_open() -> str:
    """FR-23: an unfinished consultation started before this has expired."""
    return clock.iso(clock.now() - timedelta(hours=EXPIRY_HOURS))


def expire_old(api: Api, user) -> None:
    """FR-23: an unfinished consultation older than 24 h becomes ABANDONED."""
    old = api.db.all("SELECT id FROM consultations WHERE user_id = ? AND status = 'IN_PROGRESS' AND started_at < ?",
                     (user["id"], oldest_open()))
    abandoned = []
    with api.db.transaction() as tx:
        for row in old:   # the version goes up, so an answer being processed now cannot bring it back
            if tx.execute("UPDATE consultations SET status = 'ABANDONED', version = version + 1 WHERE id = ? "
                          "AND status = 'IN_PROGRESS'", (row["id"],)).rowcount:
                abandoned.append(row["id"])
    events_safely(lambda: [observability.emit("consultation.abandoned", consultationHash=api.log_hash(c))
                           for c in abandoned])


def housekeeping(api: Api) -> None:
    """SRS §8.6: delete what is no longer needed, for every account: some people never come back. Called when the server
    starts and at each sign-in, so nothing has to run on a schedule."""
    now = clock.now()
    with api.db.transaction() as tx:
        tx.execute("DELETE FROM refresh_tokens WHERE expires_at <= ?", (clock.iso(now),))
        tx.execute("DELETE FROM idempotency_keys WHERE created_at < ?", (clock.iso(now - timedelta(hours=IDEMPOTENCY_HOURS)),))
        tx.execute("DELETE FROM consultations WHERE status IN ('IN_PROGRESS', 'ABANDONED') AND started_at < ?",
                   (clock.iso(now - timedelta(hours=EXPIRY_HOURS, days=UNFINISHED_DAYS)),))


def load_consultation(api: Api, user, consultation_id: str):
    query = "SELECT * FROM consultations WHERE id = ? AND user_id = ?"
    row = api.db.one(query, (consultation_id, user["id"]))
    if row is not None and row["status"] == "IN_PROGRESS" and row["started_at"] < oldest_open():
        expire_old(api, user)   # FR-23: also when no one opened Home or History since
        row = api.db.one(query, (consultation_id, user["id"]))
    if row is None:
        fail("E-CONS-003", 404)
    state = api.open_consultation(row)
    if row["status"] == "IN_PROGRESS":   # a finished one stays as it was shown (FR-37)
        state["language"] = user["language"]   # FR-38: changed on the way → the next question follows
    return row, state


def unfinished(api: Api, profile_id: str):
    """FR-13: the unfinished consultation of this profile, if there is one (the newest, for old data)."""
    return api.db.one("SELECT * FROM consultations WHERE profile_id = ? AND status = 'IN_PROGRESS' "
                      "ORDER BY started_at DESC", (profile_id,))


def commit(api: Api, user, row_id: str, state: dict, version: int, key: str | None = None,
           fingerprint: str | None = None, reply: dict | None = None, raised=()) -> bool:
    """Save the state if nobody changed the consultation since it was read (optimistic check on `version`),
    together with the Idempotency-Key and its reply, and the audit event of the danger signs this step raised.
    False = it changed meanwhile: read it again and retry."""
    now, running = clock.now(), state["status"] == "IN_PROGRESS"
    with api.db.transaction() as tx:
        saved = tx.execute("UPDATE consultations SET status = ?, completed_at = COALESCE(completed_at, ?), "
                           "state_enc = ?, version = ? WHERE id = ? AND version = ?",
                           ("IN_PROGRESS" if running else "DONE", None if running else clock.iso(now),
                            api.seal_consultation(state, row_id, user["id"]), version + 1, row_id, version))
        if saved.rowcount != 1:
            return False
        if raised:   # SEC-14 / FR-17: sign codes only, no answers, and nothing that points to a person or to
            # this consultation, which is encrypted health data (P3)
            audit.record(tx, "DANGER_NOTICE", None, "Consultation", None,
                         {"signCodes": list(raised), "dangerLevel": state["dangerLevel"],
                          "dataVersion": state["dataVersion"]}, actor_type="SYSTEM")
        if key:
            tx.execute("DELETE FROM idempotency_keys WHERE created_at < ?",
                       (clock.iso(now - timedelta(hours=IDEMPOTENCY_HOURS)),))
            tx.execute("INSERT INTO idempotency_keys (consultation_id, idem_key, request_hash, response_enc, "
                       "created_at) VALUES (?, ?, ?, ?, ?)",
                       (row_id, key, fingerprint, api.vault.seal(reply, "idempotency_keys", row_id, key),
                        clock.iso(now)))
    return True
