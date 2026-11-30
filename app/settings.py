"""Project paths and the sign-in settings.

The database location is configured in app/database.py (CARRENTAL_DB_URL,
default data/carrental.db). data/examples/ holds the seed data that
scripts/seed.py loads and the tests use.

Sign-in settings come only from environment variables, locally from .env
(see .env.example) and on Railway from the service variables. No secret has a
default: the app refuses to start without CARRENTAL_SECRET_KEY.
"""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "data" / "examples"
TEMPLATES_DIR = PROJECT_ROOT / "app" / "templates"
STATIC_DIR = PROJECT_ROOT / "app" / "static"

MIN_SECRET_LENGTH = 32
DEFAULT_TOKEN_MINUTES = 60
TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AuthSettings:
    secret_key: str
    token_minutes: int
    cookie_secure: bool  # true on Railway (HTTPS); false for http://localhost
    public_url: str | None  # e.g. https://citycar.up.railway.app; builds the passkey callback URL
    pocketid_issuer: str | None
    pocketid_client_id: str | None
    pocketid_client_secret: str | None

    @property
    def pocketid_enabled(self) -> bool:
        return bool(self.pocketid_issuer and self.pocketid_client_id
                    and self.pocketid_client_secret)


def _optional(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


def load_auth_settings() -> AuthSettings:
    secret_key = os.environ.get("CARRENTAL_SECRET_KEY", "")
    if len(secret_key) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            "CARRENTAL_SECRET_KEY must be set to a random value of at least "
            f"{MIN_SECRET_LENGTH} characters. See .env.example."
        )
    token_minutes = os.environ.get("CARRENTAL_TOKEN_MINUTES", str(DEFAULT_TOKEN_MINUTES))
    if not token_minutes.isdigit() or int(token_minutes) <= 0:
        raise RuntimeError("CARRENTAL_TOKEN_MINUTES must be a positive whole number.")
    public_url = _optional("CARRENTAL_PUBLIC_URL")
    issuer = _optional("POCKETID_ISSUER")
    return AuthSettings(
        secret_key=secret_key,
        token_minutes=int(token_minutes),
        cookie_secure=os.environ.get("CARRENTAL_COOKIE_SECURE", "").lower() in TRUE_VALUES,
        public_url=public_url.rstrip("/") if public_url else None,
        pocketid_issuer=issuer.rstrip("/") if issuer else None,
        pocketid_client_id=_optional("POCKETID_CLIENT_ID"),
        pocketid_client_secret=_optional("POCKETID_CLIENT_SECRET"),
    )


@lru_cache
def get_auth_settings() -> AuthSettings:
    """Read once; app/main.py calls this at startup so a missing secret fails fast."""
    return load_auth_settings()
