"""Settings read from environment variables (see .env.example). No secrets in code."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes"}


def _load_dotenv() -> None:
    """Read KEY=VALUE lines from the repo's .env into the environment (existing variables win)."""
    path = Path(__file__).resolve().parents[2] / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


DEMO_ENCRYPTION_KEY = "local-demo-key-change-me"
DEMO_JWT_SECRET = "local-demo-jwt-secret-change-me"


@dataclass(frozen=True)
class Settings:
    database_url: str
    public_deployment: bool  # SRS FR-39 / NFR-23: DRAFT clinical data is refused when True
    encryption_secret: str
    clinical_bundle: str
    jwt_secret: str = DEMO_JWT_SECRET  # signs the access tokens (SEC-01); never in code for a real deployment
    # SRS §9.1 rate limits [Proposed]; 429 E-SYS-002 with Retry-After when exceeded.
    user_requests_per_minute: int = 60
    auth_requests_per_minute: int = 10  # per IP address, on register, login and refresh
    consultations_per_hour: int = 10    # per user (SEC-12)

    def check(self) -> "Settings":
        """SEC-07: a public deployment must bring its own secrets; the demo values are refused."""
        if self.public_deployment:
            if "change-me" in self.jwt_secret or len(self.jwt_secret) < 12:
                raise RuntimeError("set SAHTI_JWT_SECRET to a long random value for a public deployment")
            if "change-me" in self.encryption_secret or len(self.encryption_secret) < 12:
                raise RuntimeError("set SAHTI_FIELD_ENCRYPTION_KEY to a long random value for a public deployment")
        return self

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv()
        return cls(
            database_url=os.getenv("SAHTI_DATABASE_URL", "sqlite:///./sahti.db"),
            public_deployment=_flag("SAHTI_PUBLIC_DEPLOYMENT", False),
            encryption_secret=os.getenv("SAHTI_FIELD_ENCRYPTION_KEY", DEMO_ENCRYPTION_KEY),
            clinical_bundle=os.getenv("SAHTI_CLINICAL_BUNDLE", "demo_v1"),
            jwt_secret=os.getenv("SAHTI_JWT_SECRET", DEMO_JWT_SECRET),
            user_requests_per_minute=int(os.getenv("SAHTI_USER_REQUESTS_PER_MINUTE", "60")),
            auth_requests_per_minute=int(os.getenv("SAHTI_AUTH_REQUESTS_PER_MINUTE", "10")),
            consultations_per_hour=int(os.getenv("SAHTI_CONSULTATIONS_PER_HOUR", "10")),
        )
