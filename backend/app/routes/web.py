"""The web client: its page, its files, and the health check (API-26)."""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.engine import consultation as cons
from app.responses import HealthOut
from app.state import API, Api

router = APIRouter(prefix="/api/v1")
log = logging.getLogger("sahti")
WEB_SRC = Path(__file__).resolve().parents[2] / "web"


@router.get("/health", responses={200: {"model": HealthOut}})
def health(api: Api = API):
    """Liveness check (API-26). Never returns personal data."""
    snap = api.snap
    return {"status": "ok", "activeDataVersion": snap.version if snap else None,
            "dataStatus": snap.review_status if snap else None, "modelVersion": cons.MODEL_VERSION}


@lru_cache(maxsize=2)
def _page_policy(page: Path, _changed: int) -> str:
    """The page may load only this server's files, and run only its own scripts: the files under /static and the inline
    ones that index.html holds, each named by its hash. Injected code would not run."""
    inline = re.findall(r"<script>(.*?)</script>", page.read_text(encoding="utf-8"), re.S)
    hashes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()}'" for code in inline)
    return ("default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
            f"img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' {hashes}")


def _web_dir() -> Path:
    """The un-built client is the default. SAHTI_WEB_DIST=1 serves the optional build, unless it is stale."""
    dist = WEB_SRC / "dist"
    if os.getenv("SAHTI_WEB_DIST", "").lower() not in {"1", "true", "yes"}:
        return WEB_SRC
    if not (dist / "index.html").exists():
        log.warning("SAHTI_WEB_DIST is set but backend/web/dist is missing; serving the source")
        return WEB_SRC
    newest_src = max(f.stat().st_mtime for f in WEB_SRC.rglob("*") if f.is_file() and dist not in f.parents)
    if newest_src > (dist / "build.json").stat().st_mtime:
        log.warning("backend/web/dist is older than the source; serving the source (run scripts/build_web.py)")
        return WEB_SRC
    return dist


def install(app: FastAPI) -> None:
    web_dir = _web_dir()
    if not web_dir.exists():
        return
    app.mount("/static", StaticFiles(directory=web_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        page = web_dir / "index.html"
        return FileResponse(page, headers={"Content-Security-Policy": _page_policy(page, page.stat().st_mtime_ns)})
