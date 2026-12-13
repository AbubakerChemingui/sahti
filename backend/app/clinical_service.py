"""Clinical data import, validation report and activation (SRS FR-39, FR-40, API-22 – API-24, SDD SD-03).

- ``import_bundle`` stores the uploaded files as a new version, VALID (status IMPORTED) or INVALID
  (status REJECTED) with every per-row error, and a diff against the active version. It never
  changes what users get.
- ``activate`` runs the FR-39 gate in order — (1) anything but VALIDATED refused in a public deployment, (2) safety
  suite coverage, (3) model compatibility, (4) safety suite at 100 % — and only then switches the
  active version, together with its audit event in one transaction (DR-05). Any failure changes
  nothing. New consultations use the new version; in-progress ones keep theirs (§16.3).

Versions imported here are stored in the database and named ``v<number>``. The DRAFT demo bundle
shipped with the code (``backend/clinical_data/demo_v1``) stays the active data until a first
version is activated.

The database is the only record of which version is active: every server process reads it on each
request (one small query; the parsed versions are cached), so an activation reaches all processes at
once and two concurrent activations cannot leave a process serving another version than the database.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from app import clinical
from app.clinical import BundleError, Snapshot
from app.db import Database
from app.engine import model_registry, safety_suite

VERSION_NAME = re.compile(r"^v(\d+)$")


class ActivationRefused(Exception):
    """FR-39: the version cannot be activated; nothing was changed (E-DATA-003)."""

    def __init__(self, check: str, detail: str, details: Optional[list] = None):
        super().__init__(detail)
        self.check, self.detail, self.details = check, detail, details or []


class UnknownImport(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _publishable(review_status: str, public_deployment: bool) -> bool:
    """FR-39 check 1 / NFR-23: only VALIDATED data in a public deployment (an empty or unknown status included)."""
    return review_status == "VALIDATED" or not public_deployment


def write_audit(tx, actor_type: str, actor_hash: Optional[str], action: str, entity_type: Optional[str] = None,
                entity_ref: Optional[str] = None, summary: Optional[dict] = None,
                created_at: Optional[str] = None) -> None:
    """FR-40 / SEC-14: one AuditEvent. Called inside the caller's transaction, so a failure here rolls the action
    back. The summary holds codes, counts and hashes only — never personal data (P1, §8.8). `created_at` lets the
    API pass its own clock."""
    tx.execute("INSERT INTO audit_events (actor_type, actor_hash, action, entity_type, entity_ref, summary, created_at) "
               "VALUES (?, ?, ?, ?, ?, ?, ?)",
               (actor_type, actor_hash, action, entity_type, entity_ref,
                json.dumps(summary, ensure_ascii=False, sort_keys=True) if summary is not None else None,
                created_at or _now()))


def diff_summary(old: dict, new: dict) -> dict:
    """{file: {added, changed, removed}} by each file's key column (API-23, FR-40)."""
    summary = {}
    for name in sorted(set(old) | set(new)):
        if name not in clinical.COLUMNS:
            continue
        try:
            before = {clinical.key_of(name, r): r for r in clinical.parse_csv(name, old[name])} if name in old else {}
            after = {clinical.key_of(name, r): r for r in clinical.parse_csv(name, new[name])} if name in new else {}
        except BundleError:
            continue  # not UTF-8: reported as an error, no diff
        summary[name] = {"added": len(after.keys() - before.keys()),
                         "changed": sum(1 for k in after.keys() & before.keys() if after[k] != before[k]),
                         "removed": len(before.keys() - after.keys())}
    return summary


class ClinicalDataService:
    def __init__(self, db: Database, public_deployment: bool, default_bundle: str):
        self.db = db
        self.public_deployment = public_deployment
        self.default_bundle = default_bundle
        self._cache: dict = {}
        self._failed: dict = {}   # name -> error text, so a broken version is not re-parsed on every request
        self._activation = threading.Lock()

    # ------------------------------------------------------------------ reading versions
    def active_name(self) -> str:
        row = self.db.one("SELECT version FROM clinical_versions WHERE status = 'ACTIVE'")
        return f"v{row['version']}" if row else self.default_bundle

    def files_of(self, name: str) -> dict:
        match = VERSION_NAME.match(name)
        if match:
            rows = self.db.all("SELECT name, content FROM clinical_files WHERE version = ?", (int(match.group(1)),))
            return {r["name"]: bytes(r["content"]) for r in rows}
        return clinical.bundle_files(clinical.BUNDLE_DIR / name)

    def load_version(self, name: str) -> Snapshot:
        """A version by name, from the database (v<n>) or the shipped folder; cached, read-only."""
        if name in self._failed:
            raise BundleError(self._failed[name])
        if name not in self._cache:
            try:
                if VERSION_NAME.match(name):
                    self._cache[name] = clinical.load_files(self.files_of(name), version=name)
                else:
                    self._cache[name] = clinical.load_bundle(name)
            except (BundleError, OSError) as exc:
                self._failed[name] = str(exc)
                raise BundleError(str(exc)) from None
        return self._cache[name]

    def load_active(self) -> Snapshot:
        """The version the database marks ACTIVE (or the shipped bundle), checked again for publication."""
        snap = self.load_version(self.active_name())
        if not _publishable(snap.review_status, self.public_deployment):
            raise BundleError(f"{snap.review_status or 'unreviewed'} clinical data is refused in a public "
                              "deployment (FR-39, E-DATA-003)")
        return snap

    def recent_imports(self, actor_hash: str) -> list:
        """API-22 rate limit: this admin's imports of the last hour, oldest first. Counted from the audit log,
        so the limit holds across server processes and restarts."""
        since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")
        rows = self.db.all("SELECT created_at FROM audit_events WHERE action = 'CLINICAL_DATA_IMPORT' "
                           "AND actor_hash = ? AND created_at >= ? ORDER BY created_at", (actor_hash, since))
        return [datetime.fromisoformat(r["created_at"]) for r in rows]

    # ------------------------------------------------------------------ API-22
    def import_bundle(self, files: dict, actor_hash: str) -> str:
        """Validate and store the upload as a new inactive version; returns the importId."""
        errors, snap = [], None
        try:
            snap = clinical.load_files(files, version="import")
        except BundleError as exc:
            errors = exc.errors
        manifest = {}
        try:
            rows = clinical.parse_csv("manifest.csv", files.get("manifest.csv", b""))
            manifest = rows[0] if rows else {}
        except BundleError:
            pass
        try:
            diff = diff_summary(self.files_of(self.active_name()), files)
        except Exception:  # the active version's files could not be read: no diff, the import still works
            diff = {}
        import_id = uuid.uuid4().hex
        status = "IMPORTED" if snap is not None else "REJECTED"
        with self.db.transaction() as tx:
            # Portable SQL (ADR-13): the number is taken inside the transaction, no driver-specific lastrowid.
            version = tx.one("SELECT COALESCE(MAX(version), 0) + 1 AS n FROM clinical_versions")["n"]
            tx.execute(
                "INSERT INTO clinical_versions (version, import_id, status, review_status, reviewer_name, "
                "content_hash, bank_hash, errors, diff, imported_by, imported_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (version, import_id, status, (manifest.get("reviewStatus") or "").strip() or None,
                 (manifest.get("reviewerName") or "").strip() or None, clinical.content_hash(files),
                 snap.bank_hash if snap else None, json.dumps(errors, ensure_ascii=False), json.dumps(diff),
                 actor_hash, _now()))
            for name, content in files.items():
                tx.execute("INSERT INTO clinical_files (version, name, content) VALUES (?, ?, ?)",
                           (version, name, content))
            write_audit(tx, "ADMIN", actor_hash, "CLINICAL_DATA_IMPORT", "ClinicalDataVersion", f"v{version}", {
                "importId": import_id, "status": "VALID" if snap else "INVALID", "errorCount": len(errors),
                "contentHash": clinical.content_hash(files), "diff": diff})
        return import_id

    # ------------------------------------------------------------------ API-23
    def _row(self, import_id: str):
        row = self.db.one("SELECT * FROM clinical_versions WHERE import_id = ?", (import_id,))
        if row is None:
            raise UnknownImport(import_id)
        return row

    def report(self, import_id: str) -> dict:
        row = self._row(import_id)
        return {"importId": import_id, "dataVersion": f"v{row['version']}",
                "status": "INVALID" if row["status"] == "REJECTED" else "VALID",
                "versionStatus": row["status"], "reviewStatus": row["review_status"],
                "reviewerName": row["reviewer_name"], "contentHash": row["content_hash"],
                "errors": json.loads(row["errors"]), "diffSummary": json.loads(row["diff"]),
                "importedAt": row["imported_at"], "activatedAt": row["activated_at"]}

    # ------------------------------------------------------------------ API-24
    def activate(self, import_id: str, actor_hash: str) -> tuple:
        """FR-39 gate, then the atomic switch. Returns (snapshot, activatedAt); raises ActivationRefused."""
        with self._activation:
            row = self._row(import_id)
            name = f"v{row['version']}"
            if row["status"] == "REJECTED":
                raise ActivationRefused("VALIDATION", "the import is INVALID: fix the errors of its report and "
                                                      "import it again", json.loads(row["errors"]))
            if row["status"] == "ACTIVE":
                raise ActivationRefused("ALREADY_ACTIVE", f"{name} is already the active version")
            try:  # the stored files are validated again: what is activated is what is checked
                snap = clinical.load_files(self.files_of(name), version=name)
            except BundleError as exc:
                raise ActivationRefused("VALIDATION", "the stored files no longer pass validation", exc.errors) from None
            # (1) only VALIDATED data outside the local course demo
            if not _publishable(snap.review_status, self.public_deployment):
                raise ActivationRefused("DRAFT_IN_PUBLIC_DEPLOYMENT",
                                        "only a VALIDATED version can be activated in a public deployment")
            # (2) every item has its minimum safety cases
            gaps = safety_suite.coverage(snap)
            if gaps:
                raise ActivationRefused("SUITE_COVERAGE", f"{len(gaps)} item(s) lack their safety cases", gaps)
            # (3) the deployed models fit this question bank
            if not model_registry.is_compatible(snap.bank_hash):
                raise ActivationRefused("MODEL_COMPATIBILITY", "the question bank differs from the one the "
                                                               "deployed models were trained on")
            # (4) the safety suite passes at 100 %
            report = safety_suite.run(snap)
            if report["failed"]:
                raise ActivationRefused("SAFETY_SUITE", f"{len(report['failed'])} of {report['total']} safety "
                                                        "case(s) failed", report["failed"])
            previous = self.active_name()
            try:  # FR-40: what this activation changes, against the version it replaces (not the import-time one)
                diff = diff_summary(self.files_of(previous), self.files_of(name))
            except Exception:
                diff = {}
            activated_at = _now()
            with self.db.transaction() as tx:
                tx.execute("UPDATE clinical_versions SET status = 'RETIRED' WHERE status = 'ACTIVE'")
                tx.execute("UPDATE clinical_versions SET status = 'ACTIVE', activated_at = ? WHERE version = ?",
                           (activated_at, row["version"]))
                write_audit(tx, "ADMIN", actor_hash, "CLINICAL_DATA_ACTIVATE", "ClinicalDataVersion", name, {
                    "importId": import_id, "previousVersion": previous, "reviewStatus": snap.review_status,
                    "contentHash": snap.content_hash, "bankHash": snap.bank_hash,
                    "diff": diff,
                    "safetySuite": {"total": report["total"], "passed": report["passed"]}})
            self._cache[name] = snap
            self._failed.pop(name, None)
            return snap, activated_at

    def record_refusal(self, import_id: str, actor_hash: str, refused: ActivationRefused) -> None:
        """A refused activation changes nothing, but the attempt is traced (FR-40)."""
        row = self.db.one("SELECT version FROM clinical_versions WHERE import_id = ?", (import_id,))
        with self.db.transaction() as tx:
            write_audit(tx, "ADMIN", actor_hash, "CLINICAL_DATA_ACTIVATE_REFUSED", "ClinicalDataVersion",
                        f"v{row['version']}" if row else None,
                        {"importId": import_id, "check": refused.check, "problemCount": len(refused.details)})
