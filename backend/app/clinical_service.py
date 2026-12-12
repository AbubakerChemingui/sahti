"""Clinical data import, validation report and activation (SRS FR-39, FR-40, API-22 – API-24, SDD SD-03).

- ``import_bundle`` stores the uploaded files as a new version, VALID (status IMPORTED) or INVALID
  (status REJECTED) with every per-row error, and a diff against the active version. It never
  changes what users get.
- ``activate`` runs the FR-39 gate in order — (1) DRAFT refused in a public deployment, (2) safety
  suite coverage, (3) model compatibility, (4) safety suite at 100 % — and only then switches the
  active version, together with its audit event in one transaction (DR-05). Any failure changes
  nothing. New consultations use the new version; in-progress ones keep theirs (§16.3).

Versions imported here are stored in the database and named ``v<number>``. The DRAFT demo bundle
shipped with the code (``backend/clinical_data/demo_v1``) stays the active data until a first
version is activated.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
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


def write_audit(tx, actor_type: str, actor_hash: Optional[str], action: str, entity_type: Optional[str] = None,
                entity_ref: Optional[str] = None, summary: Optional[dict] = None) -> None:
    """FR-40: one AuditEvent. Called inside the caller's transaction, so a failure here rolls the action back.
    The summary holds codes, counts and hashes only — never personal data (P1, §8.8)."""
    tx.execute("INSERT INTO audit_events (actor_type, actor_hash, action, entity_type, entity_ref, summary, created_at) "
               "VALUES (?, ?, ?, ?, ?, ?, ?)",
               (actor_type, actor_hash, action, entity_type, entity_ref,
                json.dumps(summary, ensure_ascii=False, sort_keys=True) if summary is not None else None, _now()))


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
        if name not in self._cache:
            if VERSION_NAME.match(name):
                self._cache[name] = clinical.load_files(self.files_of(name), version=name)
            else:
                self._cache[name] = clinical.load_bundle(name)
        return self._cache[name]

    def load_active(self) -> Snapshot:
        snap = self.load_version(self.active_name())
        if snap.review_status == "DRAFT" and self.public_deployment:
            raise BundleError("DRAFT clinical data is refused in a public deployment (FR-39, E-DATA-003)")
        return snap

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
            cursor = tx.execute(
                "INSERT INTO clinical_versions (import_id, status, review_status, reviewer_name, content_hash, "
                "bank_hash, errors, diff, imported_by, imported_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (import_id, status, (manifest.get("reviewStatus") or "").strip() or None,
                 (manifest.get("reviewerName") or "").strip() or None, clinical.content_hash(files),
                 snap.bank_hash if snap else None, json.dumps(errors, ensure_ascii=False), json.dumps(diff),
                 actor_hash, _now()))
            version = cursor.lastrowid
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
            # (1) DRAFT data only on the local course demo
            if snap.review_status == "DRAFT" and self.public_deployment:
                raise ActivationRefused("DRAFT_IN_PUBLIC_DEPLOYMENT",
                                        "a DRAFT version cannot be activated in a public deployment")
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
            activated_at = _now()
            with self.db.transaction() as tx:
                tx.execute("UPDATE clinical_versions SET status = 'RETIRED' WHERE status = 'ACTIVE'")
                tx.execute("UPDATE clinical_versions SET status = 'ACTIVE', activated_at = ? WHERE version = ?",
                           (activated_at, row["version"]))
                write_audit(tx, "ADMIN", actor_hash, "CLINICAL_DATA_ACTIVATE", "ClinicalDataVersion", name, {
                    "importId": import_id, "previousVersion": previous, "reviewStatus": snap.review_status,
                    "contentHash": snap.content_hash, "bankHash": snap.bank_hash,
                    "diff": json.loads(row["diff"]),
                    "safetySuite": {"total": report["total"], "passed": report["passed"]}})
            self._cache[name] = snap
            return snap, activated_at

    def record_refusal(self, import_id: str, actor_hash: str, refused: ActivationRefused) -> None:
        """A refused activation changes nothing, but the attempt is traced (FR-40)."""
        row = self.db.one("SELECT version FROM clinical_versions WHERE import_id = ?", (import_id,))
        with self.db.transaction() as tx:
            write_audit(tx, "ADMIN", actor_hash, "CLINICAL_DATA_ACTIVATE_REFUSED", "ClinicalDataVersion",
                        f"v{row['version']}" if row else None,
                        {"importId": import_id, "check": refused.check, "problemCount": len(refused.details)})
