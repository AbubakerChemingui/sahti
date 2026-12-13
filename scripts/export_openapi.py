"""Write the API contract, docs/api/openapi.json, from the FastAPI app (SRS §9, NFR-19a, ADR 0008).

Usage:  python scripts/export_openapi.py          # rewrite docs/api/openapi.json
        python scripts/export_openapi.py --check  # exit 1 if docs/api/openapi.json is out of date (used by the tests)

The file is generated, never edited by hand. To change the contract, change the code (the endpoints in app/main.py,
the request bodies in app/schemas.py, the replies in app/responses.py), run this script and commit the file with
the code. Keys are sorted, so the same code always gives the same file.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs" / "api" / "openapi.json"
COMMAND = "python scripts/export_openapi.py"


def render() -> str:
    """The contract as text. The app is built only to read its routes: its database is in memory, so no database
    file is created or changed, and the settings do not change the routes."""
    os.environ["SAHTI_DATABASE_URL"] = "sqlite:///:memory:"
    os.environ["SAHTI_PUBLIC_DEPLOYMENT"] = "false"   # a public deployment's checks need its secrets; not needed here
    os.environ["SAHTI_SCRYPT_N"] = "1024"             # the start-up password hash: nothing is stored, so keep it quick
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import app

    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    shown = CONTRACT.relative_to(ROOT).as_posix()
    if "--check" in argv:
        current = CONTRACT.read_text(encoding="utf-8") if CONTRACT.exists() else ""
        if current != text:
            print(f"{shown} does not match the code. Refresh it with `{COMMAND}`, check the change and commit it.")
            return 1
        print(f"{shown} matches the code.")
        return 0
    CONTRACT.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
