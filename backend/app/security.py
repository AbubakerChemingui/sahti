"""Passwords, tokens and field encryption (SRS SEC-01, SEC-06, NFR-07).

Choices (ADR 0004, ADR 0006):
* passwords: scrypt from the standard library, OWASP parameters (N=2^17, r=8, p=1);
* access tokens: JWT signed with HS256, 15 minutes (SEC-01), written and checked here with the standard
  library: only the one header this server writes is accepted, so "alg: none" and algorithm swaps fail;
* refresh tokens: random opaque values stored as SHA-256 hashes, 30 days, rotated on use (SEC-01);
* health data: AES-256-GCM per record with a random 96-bit nonce (`cryptography` package).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SCRYPT_N = int(os.getenv("SAHTI_SCRYPT_N", str(2 ** 17)))  # tests lower it to stay fast
_SCRYPT_R, _SCRYPT_P = 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P,
                            maxmem=256 * 1024 * 1024, dklen=32)
    return f"scrypt${_SCRYPT_N}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, salt, digest = stored.split("$")
        check = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=_SCRYPT_R,
                               p=_SCRYPT_P, maxmem=256 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(check, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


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


class FieldCipher:
    """AES-256-GCM for P3 health data. The key comes from SAHTI_FIELD_ENCRYPTION_KEY (never from code)."""

    def __init__(self, secret: str):
        # Any secret string is turned into a 32-byte key; a real deployment uses a long random value.
        self._aes = AESGCM(hashlib.sha256(secret.encode()).digest())

    def encrypt(self, value) -> str:
        nonce = secrets.token_bytes(12)
        data = self._aes.encrypt(nonce, json.dumps(value, ensure_ascii=False).encode(), None)
        return base64.b64encode(nonce + data).decode()

    def decrypt(self, blob: str):
        raw = base64.b64decode(blob)
        return json.loads(self._aes.decrypt(raw[:12], raw[12:], None).decode())
