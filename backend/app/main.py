"""Sahti: the API (SRS §9) and the web client, put together.

Run locally:  uvicorn app.main:app --reload --app-dir backend --port 8001   →  http://127.0.0.1:8001/

    routes/     the endpoints, one module per group
    gates.py    who may call them, and how often
    store.py    profiles and consultations in the database
    engine/     the consultation itself: danger signs, questions, illness, medicines (no web, no database)
    state.py    what the server holds: settings, database, vault, mailbox, active clinical data
"""
from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from app import __version__, errors, observability
from app.config import Settings, _flag
from app.middleware import log_requests
from app.responses import ErrorOut
from app.routes import account, admin, consultations, profiles, web
from app.state import Api
from app.store import housekeeping

# The OpenAPI contract (NFR-19a, ADR 0008): docs/api/openapi.json, written by scripts/export_openapi.py. Each
# endpoint names its reply model in `responses=` (app/responses.py): documentation only, the reply itself is
# sent as built and never filtered.
ERROR_REPLY = {"model": ErrorOut, "description": "An error, always with this body (SRS §9.1, codes in §14): 400, "
                                                 "401, 403, 404, 409, 429 (with Retry-After), 500 or 503."}


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Sahti API", version=__version__, responses={"default": ERROR_REPLY})
    app.state.api = Api(settings or Settings.from_env())
    housekeeping(app.state.api)
    app.add_middleware(GZipMiddleware, minimum_size=1024)   # text assets and JSON are sent compressed
    # NFR-09 / §14.4: uvicorn's access log prints the client's IP address and the raw ids in the path. The request
    # log of app/middleware.py replaces it with the ids hashed. uvicorn sets up its loggers before it loads the
    # app (also with --reload, --workers or --factory), so turning that logger off here lasts.
    logging.getLogger("uvicorn.access").disabled = True
    errors.install(app)
    app.middleware("http")(log_requests)
    for group in (web, account, profiles, consultations, admin):
        app.include_router(group.router)
    web.install(app)
    return app


# §15.1: JSON lines in a public deployment, readable text for the local demo; SAHTI_LOG_FORMAT overrides both.
observability.configure_logging(os.getenv("SAHTI_LOG_FORMAT")
                                or ("json" if _flag("SAHTI_PUBLIC_DEPLOYMENT") else "text"))
app = create_app()
