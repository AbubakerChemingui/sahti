"""Who may call an endpoint, and how often (SRS §9.1, SEC-01 – SEC-04, SEC-09).

The gates are dependencies, so they run before the body is checked: authenticated → role → disclaimer acknowledged →
consent given. An endpoint names the one it needs: `user=PATIENT`, `user=PATIENT_WRITE`, `admin=ADMIN`…
"""
from __future__ import annotations

from fastapi import Depends, Request, Security
from fastapi.security import HTTPBearer

from app import audit, clock, limits
from app.errors import fail, too_many
from app.security import keyed_hash, read_access_token
from app.state import API, Api


def throttle(api: Api, bucket: str, limit: int, window_seconds: int) -> None:
    wait = limits.hit(api.db, bucket, limit, window_seconds, clock.now())
    if wait:
        too_many(wait, f"at most {limit} requests per {window_seconds} seconds")


def throttle_ip(request: Request, api: Api = API) -> None:
    """§9.1: auth endpoints, 10 requests per minute per IP address. Behind a reverse proxy, run uvicorn with
    --proxy-headers so that this is the caller's address, not the proxy's."""
    ip = request.client.host if request.client else "unknown"
    throttle(api, "ip:" + keyed_hash(api.settings.jwt_secret, ip), api.settings.auth_requests_per_minute, 60)


def access_claims(api: Api, request: Request) -> dict | None:
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else ""
    return read_access_token(api.settings.jwt_secret, token, int(clock.now().timestamp())) if token else None


def current_user(api: Api, request: Request, need_disclaimer: bool = True, role: str | None = "USER", lookup: bool = False):
    """The caller's account. `role` (SEC-03): patient endpoints need USER, so an ADMIN account cannot read
    patient data; admin endpoints need ADMIN; None = any role (own account, logout, reference lists).
    `lookup`: a search in the lists while the user types, counted apart with four times the limit (I11-Q3)."""
    claims = access_claims(api, request)
    # The sign-in must still be open (not logged out, not revoked after a replayed refresh token, account
    # not deleted), so a revoked access token stops at once instead of after its 15 minutes.
    row = api.db.one("SELECT u.* FROM users u WHERE u.id = ? AND EXISTS (SELECT 1 FROM refresh_tokens r "
                     "WHERE r.session_id = ? AND r.user_id = u.id AND r.used_at IS NULL AND r.expires_at > ?)",
                     (str(claims.get("sub")), str(claims.get("sid")), clock.iso(clock.now()))) if claims else None
    if row is None:
        fail("E-AUTH-001", 401)
    request.state.lang = row["language"]
    bucket, limit = ("lookup:", 4) if lookup else ("user:", 1)
    throttle(api, bucket + api.log_hash(row["id"]), limit * api.settings.user_requests_per_minute, 60)
    if role is not None and row["role"] != role:
        fail("E-AUTH-002", 403)
    if need_disclaimer and row["disclaimer_version"] != audit.DISCLAIMER_VERSION:   # FR-05: a new version blocks
        fail("E-CONS-002", 403)
    return row


bearer = HTTPBearer(auto_error=False)   # names the scheme in the OpenAPI contract; current_user reads the token


def signed_in(need_disclaimer: bool = True, role: str | None = "USER", need_consent: bool = False,
              lookup: bool = False):
    """The §9.1 gates as a dependency, so they run before the body is checked: authenticated → role (SEC-03) →
    disclaimer acknowledged (E-CONS-002) → for health-data writes, consent active (E-CONS-001)."""
    def dependency(request: Request, _credentials=Security(bearer), api: Api = API):
        user = current_user(api, request, need_disclaimer, role, lookup)
        if need_consent and not user["consent_at"]:
            fail("E-CONS-001", 403)
        return user
    return dependency


PATIENT = Depends(signed_in())                                     # patient endpoints
PATIENT_WRITE = Depends(signed_in(need_consent=True))              # health-data writes
ACCOUNT = Depends(signed_in(need_disclaimer=False, role=None))     # own account, any role
ANY_ROLE = Depends(signed_in(role=None, lookup=True))              # reference lists
ADMIN = Depends(signed_in(need_disclaimer=False, role="ADMIN"))    # administration (SEC-03)
