"""What the server holds while it runs: its settings, the database, the vault, the mailbox and the active clinical data.

One `Api` per application, at `app.state.api`. An endpoint receives it as `api: Api = API`.
"""
from __future__ import annotations

import logging
import re

from fastapi import Depends, Request

from app.clinical import BundleError, Snapshot
from app.clinical_service import ClinicalDataService
from app.config import DEMO_ENCRYPTION_KEY, Settings
from app.db import Database
from app.errors import fail
from app.mailer import Mailer
from app.security import hash_password, new_token
from app.vault import unlock

log = logging.getLogger("sahti")


class Api:
    """Holds the settings, the database, the vault that seals its records and the active clinical snapshot.

    The active data is the version the database marks ACTIVE (API-24), or else the bundle folder named
    by SAHTI_CLINICAL_BUNDLE (the DRAFT demo). ``snap`` reads it on every use, so an activation done by
    any server process is seen by all of them at once (FR-39: new consultations use the new version).
    """

    def __init__(self, settings: Settings):
        self.settings = settings.check()
        self.db = Database(settings.database_url)
        self.vault = unlock(self.db, settings.encryption_secret, (*settings.former_secrets, DEMO_ENCRYPTION_KEY))
        self.mailer = Mailer(settings)
        self.clinical = ClinicalDataService(self.db, settings.public_deployment, settings.clinical_bundle)
        self.data_error = None
        # Unknown emails are checked against this hash, so a login takes as long whether the account exists or not.
        self.dummy_hash = hash_password(new_token())
        _ = self.snap  # load and validate now, so a problem is logged at start-up

    def seal_profile(self, data: dict, profile_id: str, user_id: str) -> str:
        return self.vault.seal(data, "profiles", profile_id, user_id)

    def open_profile(self, row) -> dict:
        return self.vault.open(row["data_enc"], "profiles", row["id"], row["user_id"])

    def seal_consultation(self, state: dict, consultation_id: str, user_id: str) -> str:
        return self.vault.seal(state, "consultations", consultation_id, user_id)

    def open_consultation(self, row) -> dict:
        """The state, with the status to show: the row says only that it is over, the state says how it ended."""
        state = self.vault.open(row["state_enc"], "consultations", row["id"], row["user_id"])
        return {**state, "status": "ABANDONED"} if row["status"] == "ABANDONED" else state

    @property
    def snap(self) -> Snapshot | None:
        try:
            snap = self.clinical.load_active()
        except (BundleError, OSError) as exc:
            if str(exc) != self.data_error:  # log each new problem once, not on every request
                log.error("clinical data not active: %s", exc)
            self.data_error = str(exc)
            return None
        self.data_error = None
        return snap

    def need_data(self) -> Snapshot:
        snap = self.snap
        if snap is None:
            fail("E-DATA-002", 503, "no active clinical data")
        return snap

    def snapshot_of(self, state: dict) -> Snapshot:
        """In-progress consultations keep their data version (FR-39)."""
        snap = self.need_data()
        if snap.version != state["dataVersion"]:
            try:
                return self.clinical.load_version(state["dataVersion"])
            except (BundleError, OSError):
                log.error("data version %s of an in-progress consultation cannot be loaded", state["dataVersion"])
                fail("E-DATA-002", 503)
        return snap

    # -------------------------------------------------------------- ids in the logs
    def log_hash(self, value: str) -> str:
        """consultationHash and the like (§14.4): never the raw id, never a user id."""
        return self.vault.log_hash(value)

    def hashed_path(self, path: str) -> str:
        """A path for a log line, with each id replaced by its hash (NFR-09, §14.4)."""
        return re.sub(r"[0-9a-f]{32}", lambda m: "#" + self.log_hash(m.group(0)), path)


def the_api(request: Request) -> Api:
    return request.app.state.api


API = Depends(the_api)
