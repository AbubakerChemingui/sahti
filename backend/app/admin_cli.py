"""Administrator command-line tool (SRS I5-Q7: no admin screen; SCR-12 removed).

Run from the repository root, with the server running:

    python -m app.admin_cli promote someone@example.tn     # direct provisioning of an ADMIN account (SEC-03)
    python -m app.admin_cli login someone@example.tn       # asks the password, prints a 15-minute token to export
    export SAHTI_ADMIN_TOKEN=...
    python -m app.admin_cli import backend/clinical_data/demo_v2   # API-22, then prints the API-23 report
    python -m app.admin_cli report <importId>                      # API-23
    python -m app.admin_cli activate <importId>                    # API-24
    python -m app.admin_cli audit [--action ...] [--from ...] [--to ...] [--page N]   # API-25

(With PYTHONPATH=backend, or from inside backend/.) The server address is --server or SAHTI_SERVER
(default http://127.0.0.1:8001). Standard library only. Exit code 0 = done, 1 = refused or invalid,
2 = usage or connection problem.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_SERVER = "http://127.0.0.1:8001"
SHOW_PROBLEMS = 50


class Remote:
    """Calls the Sahti API. Tests replace `send`."""

    def __init__(self, server: str, token: str | None = None):
        self.server, self.token = server.rstrip("/"), token

    def send(self, method: str, url: str, body: bytes | None, headers: dict) -> tuple:
        request = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def call(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None) -> tuple:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if content_type:
            headers["Content-Type"] = content_type
        status, raw = self.send(method, self.server + "/api/v1" + path, body, headers)
        try:
            return status, json.loads(raw or b"null")
        except ValueError:
            return status, {"error": {"code": "?", "detail": raw[:200].decode("utf-8", "replace")}}


def multipart(files: dict) -> tuple:
    """Encode {name: bytes} as multipart/form-data, one part per file (API-22)."""
    boundary = "sahti-" + uuid.uuid4().hex
    chunks = []
    for name, data in files.items():
        chunks += [f"--{boundary}\r\n".encode(),
                   f'Content-Disposition: form-data; name="files"; filename="{name}"\r\n'.encode(),
                   b"Content-Type: text/csv\r\n\r\n", data, b"\r\n"]
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _error(body) -> str:
    err = (body or {}).get("error", {}) if isinstance(body, dict) else {}
    return f"{err.get('code', '?')}: {err.get('detail') or err.get('message', '')}"


# ----------------------------------------------------------------------------- commands
def promote(email: str, settings=None, out=sys.stdout) -> int:
    """Give an existing account the ADMIN role, directly in the database (SEC-03: no API can do this).
    An account with health profiles is refused: an ADMIN account must not hold patient data."""
    from app.clinical_service import write_audit
    from app.config import DEMO_ENCRYPTION_KEY, Settings
    from app.db import Database
    from app.vault import unlock

    settings = settings or Settings.from_env()
    db = Database(settings.database_url)
    vault = unlock(db, settings.encryption_secret, (*settings.former_secrets, DEMO_ENCRYPTION_KEY))
    user = db.one("SELECT id, role FROM users WHERE email_key = ?", (vault.email_key(email),))
    if user is None:
        print("No account with this email. Create it in the app first.", file=out)
        return 1
    if user["role"] == "ADMIN":
        print("This account is already an administrator.", file=out)
        return 0
    if db.one("SELECT 1 FROM profiles WHERE user_id = ? UNION SELECT 1 FROM consultations WHERE user_id = ?",
              (user["id"], user["id"])):
        print("This account has health profiles. Use a separate account for administration.", file=out)
        return 1
    with db.transaction() as tx:
        tx.execute("UPDATE users SET role = 'ADMIN' WHERE id = ?", (user["id"],))
        write_audit(tx, "SYSTEM", None, "ADMIN_ROLE_GRANTED", "User")
    print("Done: the account is now an administrator. It can no longer use the patient screens.", file=out)
    return 0


def login(remote: Remote, email: str, password: str, out=sys.stdout) -> int:
    status, body = remote.call("POST", "/auth/login", json.dumps({"email": email, "password": password}).encode(),
                               "application/json")
    if status != 200:
        print(f"Login refused ({status}) {_error(body)}", file=out)
        return 1
    print(f"export SAHTI_ADMIN_TOKEN={body['accessToken']}", file=out)
    print(f"# valid for {body['expiresIn'] // 60} minutes (SEC-01); run login again after that", file=out)
    return 0


def print_report(report: dict, out=sys.stdout) -> None:
    print(f"Import {report['importId']} → {report['dataVersion']}: {report['status']} "
          f"(review status {report.get('reviewStatus')}, hash {report['contentHash'][:16]}…)", file=out)
    errors = report["errors"]
    if errors:
        print(f"{len(errors)} error(s):", file=out)
        for e in errors[:SHOW_PROBLEMS * 4]:
            where = e["file"] or "bundle"
            if e.get("row"):
                where += f" row {e['row']}"
            if e.get("column"):
                where += f" column {e['column']}"
            print(f"  - {where}: {e['issue']}", file=out)
        if len(errors) > SHOW_PROBLEMS * 4:
            print(f"  … and {len(errors) - SHOW_PROBLEMS * 4} more (see the report with the API)", file=out)
    changes = {f: c for f, c in report["diffSummary"].items() if any(c.values())}
    if changes:
        print("Changes compared with the active version:", file=out)
        for name, c in changes.items():
            print(f"  {name}: +{c['added']} added, ~{c['changed']} changed, -{c['removed']} removed", file=out)
    else:
        print("No change compared with the active version.", file=out)


def import_bundle(remote: Remote, folder: Path, out=sys.stdout) -> int:
    files = {p.name: p.read_bytes() for p in sorted(Path(folder).glob("*.csv"))}
    if not files:
        print(f"No CSV file in {folder}", file=out)
        return 2
    body, content_type = multipart(files)
    status, reply = remote.call("POST", "/admin/clinical-data/imports", body, content_type)
    if status != 202:
        print(f"Upload refused ({status}) {_error(reply)}", file=out)
        return 1
    return report(remote, reply["importId"], out)


def report(remote: Remote, import_id: str, out=sys.stdout) -> int:
    status, body = remote.call("GET", f"/admin/clinical-data/imports/{import_id}")
    if status != 200:
        print(f"Report not available ({status}) {_error(body)}", file=out)
        return 1
    print_report(body, out)
    if body["status"] == "VALID":
        print(f"\nTo activate it:  python -m app.admin_cli activate {import_id}", file=out)
        return 0
    return 1


def activate(remote: Remote, import_id: str, out=sys.stdout) -> int:
    status, body = remote.call("POST", f"/admin/clinical-data/imports/{import_id}/activate")
    if status == 200:
        print(f"Active version is now {body['dataVersion']} (since {body['activatedAt']}).", file=out)
        print("New consultations use it; consultations already in progress keep their version.", file=out)
        return 0
    print(f"Activation refused ({status}) {_error(body)}", file=out)
    details = (body or {}).get("error", {}).get("details") or {}
    problems = details.get("problems") or []
    for p in problems[:SHOW_PROBLEMS]:
        if "issue" in p:
            print(f"  - [{p.get('group') or p.get('file')}] {p.get('item') or p.get('row') or ''}: {p['issue']}", file=out)
        else:
            print(f"  - [{p['group']}] {p['item']} — {p['case']}: {p['detail']}", file=out)
    if len(problems) > SHOW_PROBLEMS:
        print(f"  … and {len(problems) - SHOW_PROBLEMS} more", file=out)
    return 1


def audit(remote: Remote, action=None, date_from=None, date_to=None, page=1, out=sys.stdout) -> int:
    query = "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in
                     (("action", action), ("from", date_from), ("to", date_to), ("page", page)) if v)
    status, body = remote.call("GET", "/admin/audit-log" + (f"?{query}" if query else ""))
    if status != 200:
        print(f"Audit log not available ({status}) {_error(body)}", file=out)
        return 1
    for e in body["items"]:
        ref = f" {e['entityType']} {e['entityRef']}" if e.get("entityRef") else ""
        summary = json.dumps(e["summary"], ensure_ascii=False) if e.get("summary") not in (None, "") else ""
        print(f"{e['createdAt']}  {e['actorType'] or '-':6} {e['action']}{ref}  {summary}", file=out)
    pages = max(1, -(-body["total"] // body["pageSize"]))
    print(f"— page {body['page']} of {pages} ({body['total']} event(s))", file=out)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.admin_cli", description="Sahti administration (I5-Q7).")
    parser.add_argument("--server", default=os.getenv("SAHTI_SERVER", DEFAULT_SERVER))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("promote", help="give an existing account the ADMIN role (database access needed)").add_argument("email")
    sub.add_parser("login", help="print an admin token to export as SAHTI_ADMIN_TOKEN").add_argument("email")
    sub.add_parser("import", help="upload a bundle folder and print its report").add_argument("folder", type=Path)
    sub.add_parser("report", help="print the validation report of an import").add_argument("import_id")
    sub.add_parser("activate", help="activate a valid import (FR-39 checks first)").add_argument("import_id")
    log = sub.add_parser("audit", help="read the audit log")
    log.add_argument("--action")
    log.add_argument("--from", dest="date_from")
    log.add_argument("--to", dest="date_to")
    log.add_argument("--page", type=int, default=1)
    args = parser.parse_args(argv)

    if args.command == "promote":
        return promote(args.email)
    remote = Remote(args.server, os.getenv("SAHTI_ADMIN_TOKEN"))
    try:
        if args.command == "login":
            return login(remote, args.email, getpass.getpass("Password: "))
        if not remote.token:
            print("Set SAHTI_ADMIN_TOKEN first (python -m app.admin_cli login <email>).")
            return 2
        if args.command == "import":
            return import_bundle(remote, args.folder)
        if args.command == "report":
            return report(remote, args.import_id)
        if args.command == "activate":
            return activate(remote, args.import_id)
        return audit(remote, args.action, args.date_from, args.date_to, args.page)
    except urllib.error.URLError as exc:
        print(f"Cannot reach {args.server}: {exc.reason}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
