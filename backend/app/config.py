"""Settings read from environment variables (see .env.example). No secrets in code."""
from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.db import file_of


def _flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes"}


def _pairs(path: Path) -> dict:
    """The KEY=VALUE lines of a file."""
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    pairs = (line.split("=", 1) for line in lines if line and not line.startswith("#") and "=" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def _load_dotenv() -> None:
    """Read KEY=VALUE lines from the repo's .env into the environment (existing variables win)."""
    path = Path(__file__).resolve().parents[2] / ".env"
    if path.exists():
        for key, value in _pairs(path).items():
            os.environ.setdefault(key, value)


KEY, JWT = "SAHTI_FIELD_ENCRYPTION_KEY", "SAHTI_JWT_SECRET"
MIN_SECRET = 32   # characters; `secrets.token_urlsafe(32)` gives 43
# What local databases were sealed with until 2026-12-27. Everyone can read it here, so it is only used to open such a
# database one last time and seal it again with a key of its own (vault.unlock).
DEMO_ENCRYPTION_KEY = "local-demo-key-change-me"


def _missing(secret: str) -> bool:
    return not secret or "change-me" in secret   # the values of .env.example


def _own_keys(database: Path | None) -> dict:
    """SEC-07 for a local installation: random keys, made at the first start and kept in a file next to the database
    (sahti.db → sahti.key), which only this computer account can read and which git ignores."""
    made = {KEY: secrets.token_urlsafe(32), JWT: secrets.token_urlsafe(32)}
    if database is None:
        return made   # a database in memory ends with the process, and so do its keys
    path = database.with_suffix(".key")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        for _attempt in range(40):   # another process may be writing it at this moment
            kept = _pairs(path)
            if kept.get(KEY) and kept.get(JWT):
                return kept
            time.sleep(0.05)
        raise RuntimeError(f"{path.name} does not hold {KEY} and {JWT}: put the file back as it was, or delete it "
                           f"together with {database.name} to start again") from None
    with os.fdopen(file, "w", encoding="utf-8") as out:
        out.write(f"# Sahti: the keys of {database.name}, made at its first start. Without this file the accounts and health\n"
                  "# records in the database cannot be read any more. Never share it and never commit it.\n"
                  + "".join(f"{name}={value}\n" for name, value in made.items()))
    return made


@dataclass(frozen=True)
class Settings:
    database_url: str
    public_deployment: bool  # SRS FR-39 / NFR-23: DRAFT clinical data is refused when True
    encryption_secret: str = field(repr=False)
    clinical_bundle: str
    # Signs the access tokens (SEC-01). Without one, a new one for each start: every sign-in then ends with the server.
    jwt_secret: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    former_secrets: tuple = field(default=(), repr=False)   # keys that may still seal the database (vault.unlock)
    # SRS §9.1 rate limits [Proposed]; 429 E-SYS-002 with Retry-After when exceeded.
    user_requests_per_minute: int = 60
    auth_requests_per_minute: int = 10  # per IP address, on register, login and refresh
    consultations_per_hour: int = 10    # per user (SEC-12)
    # The mailbox that sends the reset codes (API-04). Without a host, messages go to the folder `outbox` next to the
    # database: enough to try the app on one computer, refused in a public deployment.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = field(default="", repr=False)
    mail_from: str = ""

    def check(self) -> Settings:
        """SEC-07: a public deployment must bring its own secrets, and a mailbox for the reset codes: without one,
        whoever forgets a password would be locked out while the app says that a code is on its way."""
        if self.public_deployment:
            for name, secret in ((JWT, self.jwt_secret), (KEY, self.encryption_secret)):
                if _missing(secret) or len(secret) < MIN_SECRET:
                    raise RuntimeError(f"set {name} to a random value of at least {MIN_SECRET} characters for a public "
                                       "deployment")
            if not (self.smtp_host and self.mail_from):
                raise RuntimeError("set SAHTI_SMTP_HOST and SAHTI_MAIL_FROM for a public deployment")
        return self

    @classmethod
    def from_env(cls) -> Settings:
        _load_dotenv()
        url = os.getenv("SAHTI_DATABASE_URL", "sqlite:///./sahti.db")
        public = _flag("SAHTI_PUBLIC_DEPLOYMENT", False)
        given = {name: os.getenv(name, "") for name in (KEY, JWT)}
        former = [os.getenv(f"{KEY}_OLD", ""), given[KEY]]
        if not public:
            path = file_of(url)
            if any(_missing(secret) for secret in given.values()):
                own = _own_keys(path)
                given = {name: own[name] if _missing(secret) else secret for name, secret in given.items()}
            elif path is not None and path.with_suffix(".key").exists():
                former.append(_pairs(path.with_suffix(".key")).get(KEY, ""))   # the installation now has a key of its own
        return cls(
            database_url=url,
            public_deployment=public,
            encryption_secret=given[KEY],
            clinical_bundle=os.getenv("SAHTI_CLINICAL_BUNDLE", "demo_v2"),
            jwt_secret=given[JWT],
            former_secrets=tuple(secret for secret in former if secret and secret != given[KEY]),
            smtp_host=os.getenv("SAHTI_SMTP_HOST", ""),
            smtp_port=int(os.getenv("SAHTI_SMTP_PORT") or 587),
            smtp_user=os.getenv("SAHTI_SMTP_USER", ""),
            smtp_password=os.getenv("SAHTI_SMTP_PASSWORD", ""),
            mail_from=os.getenv("SAHTI_MAIL_FROM", "") or os.getenv("SAHTI_SMTP_USER", ""),
            user_requests_per_minute=int(os.getenv("SAHTI_USER_REQUESTS_PER_MINUTE", "60")),
            auth_requests_per_minute=int(os.getenv("SAHTI_AUTH_REQUESTS_PER_MINUTE", "10")),
            consultations_per_hour=int(os.getenv("SAHTI_CONSULTATIONS_PER_HOUR", "10")),
        )
