"""Start the app for the browser tests (e2e/README.md), on a database of its own that each run starts empty.

Playwright runs it before the tests (`webServer` in playwright.config.js) and stops it after them. Its settings come
from the environment that playwright.config.js gives it.
"""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

db = Path(os.environ["SAHTI_E2E_DB"])
db.parent.mkdir(parents=True, exist_ok=True)
for leftover in (db, db.with_name(db.name + "-wal"), db.with_name(db.name + "-shm"), db.with_suffix(".key")):
    leftover.unlink(missing_ok=True)   # the previous run's accounts: every run starts from nothing
shutil.rmtree(db.parent / "outbox", ignore_errors=True)
os.environ["SAHTI_DATABASE_URL"] = f"sqlite:///{db}"

sys.path.insert(0, str(ROOT / "backend"))
import uvicorn  # noqa: E402  (after the environment is set: the app reads it on import)

uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.environ["SAHTI_E2E_PORT"]))
