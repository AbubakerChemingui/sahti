"""Passwords and tokens (SRS SEC-01, NFR-06). What is stored is sealed in app/vault.py.

Choices (ADR 0004, ADR 0006, ADR 0014):
* passwords: scrypt from the standard library, OWASP parameters (N=2^17, r=8, p=1), and not one of those everyone
  tries first;
* access tokens: JWT signed with HS256, 15 minutes (SEC-01), written and checked here with the standard
  library: only the one header this server writes is accepted, so "alg: none" and algorithm swaps fail;
* refresh tokens: random opaque values stored as SHA-256 hashes, 30 days, rotated on use (SEC-01);
* reset codes: 8 random digits, sent by email, stored as a hash that needs the server's key.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import unicodedata
from itertools import pairwise
from pathlib import Path

_SCRYPT_N = int(os.getenv("SAHTI_SCRYPT_N", str(2 ** 17)))  # tests lower it to stay fast
_SCRYPT_R, _SCRYPT_P = 8, 1
# One hash takes 128 MB, on purpose: it makes an attack on a stolen database expensive. So only a few may run at once.
# More than there are processors would not be faster either.
_SLOTS = threading.BoundedSemaphore(min(4, os.cpu_count() or 1))


async def password_slot():
    """A dependency of each endpoint that hashes a password: wait for a turn. Without it, 100 people who logged in at the
    same moment took 5 GB. They wait here and not in the endpoint, where each would hold one of the 40 threads that answer
    everybody else: the others then waited 9 seconds for their next question (scripts/perf/load_test.py --logins 100)."""
    while not _SLOTS.acquire(blocking=False):
        await asyncio.sleep(0.05)
    try:
        yield
    finally:
        _SLOTS.release()


def _scrypt(password: str, salt: bytes, n: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=_SCRYPT_R, p=_SCRYPT_P, maxmem=256 * 1024 * 1024, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, _SCRYPT_N)
    return f"scrypt${_SCRYPT_N}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, salt, digest = stored.split("$")
        return hmac.compare_digest(_scrypt(password, base64.b64decode(salt), int(n)), base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


def outdated(stored: str) -> bool:
    """A password hashed with other parameters than today's: it is hashed again at the next login."""
    return not stored.startswith(f"scrypt${_SCRYPT_N}$")


# The words that lists of leaked passwords put first, with those of a Tunisian or French-speaking user and of this app.
# A password made of one of them and a few digits or signs is found in the first seconds of any attack.
_FIRST_TRIED = frozenset((Path(__file__).parent / "common_passwords.txt").read_text(encoding="utf-8").split())


def easy_to_guess(password: str, email: str = "") -> bool:
    """§8.5 / NIST SP 800-63B: a common password, one made of the person's email, or one key after the other."""
    text = unicodedata.normalize("NFKC", password).lower()
    letters = re.sub(r"^[\W\d_]+|[\W\d_]+$", "", text)
    if text in _FIRST_TRIED or letters in _FIRST_TRIED:
        return True
    if len(set(text)) <= 3:   # aaaaaaaa, 12121212
        return True
    steps = {ord(after) - ord(before) for before, after in pairwise(text)}
    if steps in ({1}, {-1}):   # 12345678, 87654321, abcdefgh
        return True
    name = email.lower().partition("@")[0]
    return bool(name) and (text in (name, email.lower()) or (len(name) >= 4 and letters == re.sub(r"[\W\d_]+$", "", name)))


RESET_DIGITS = 8


def new_reset_code() -> str:
    return f"{secrets.randbelow(10 ** RESET_DIGITS):0{RESET_DIGITS}d}"


def typed_code(text: str) -> str:
    """The digits of a code as it was typed or pasted: "1234 5678", with invisible marks, or in Arabic digits."""
    return "".join(str(unicodedata.digit(c)) for c in text if c.isdecimal())


ACCESS_SECONDS = 15 * 60
_JWT_HEADER = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').rstrip(b"=").decode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign_access_token(secret: str, claims: dict) -> str:
    """A compact JWT (RFC 7519) with HS256. The claims carry ids only, never personal data."""
    payload = _b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
    signing_input = f"{_JWT_HEADER}.{payload}"
    signature = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{_b64(signature)}"


def read_access_token(secret: str, token: str, now: int) -> dict | None:
    """The claims of a token this server signed and that has not expired at `now` (epoch seconds), else None."""
    try:
        header, payload, signature = token.split(".")
        if header != _JWT_HEADER:   # the exact header we write: no "none", no other algorithm
            return None
        expected = hmac.new(secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _unb64(signature)):
            return None
        claims = json.loads(_unb64(payload))
        if not isinstance(claims, dict) or not isinstance(claims.get("exp"), int) or claims["exp"] <= now:
            return None
        return claims
    except (ValueError, TypeError):   # wrong shape, bad base64 or JSON (json errors are ValueErrors)
        return None


def keyed_hash(secret: str, value: str) -> str:
    """A salted hash for logs and lockout counters (NFR-09): the same value always gives the same hash."""
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()[:16]


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
