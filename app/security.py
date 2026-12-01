"""Passwords, access tokens, CSRF tokens and the access policy.

Plain functions without FastAPI, so they can be read and tested on their own.

- Passwords are stored only as hashes (pwdlib, Argon2) and checked with verify().
- After sign-in, by password or by passkey through Pocket ID, the app issues
  its own signed JWT. Pages carry it in an HttpOnly cookie; the API expects it
  as "Authorization: Bearer <token>".
- The token names the account (sub) only. The role is read from the database
  on every request, so a role change or a deleted account takes effect at once.
- Forms that change data carry a CSRF token derived from the token's jti, so a
  request triggered from another site, which has the cookie but not the form
  token, is rejected.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.settings import get_auth_settings

ALGORITHM = "HS256"
ISSUER = "citycar-rental"
AUDIENCE = "citycar-rental"
COOKIE_NAME = "citycar_token"
TOKEN_TYPE = "at+jwt"  # RFC 9068: marks an access token, not an ID token or other JWT
REQUIRED_CLAIMS = ["sub", "iss", "aud", "iat", "nbf", "exp", "jti"]

# The server-side policy: which role may do what. Roles are assigned in the
# users table (scripts/create_user.py), never chosen in the browser.
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "desk": frozenset({"rentals:read", "rentals:create", "rentals:handover",
                       "rentals:cancel", "customers:read"}),
    "yard": frozenset({"rentals:read", "rentals:prepare"}),
    "admin": frozenset({"rentals:read", "rentals:create", "rentals:handover",
                        "rentals:cancel", "rentals:prepare", "customers:read",
                        "admin:write"}),
}
ROLES = tuple(ROLE_PERMISSIONS)

_hasher = PasswordHash.recommended()
# Checked when the account is unknown or has no password, so that case takes
# as long as a wrong password and does not reveal which usernames exist.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


class InvalidToken(Exception):
    """The token is missing, malformed, expired, or not signed by this app."""


@dataclass(frozen=True)
class Principal:
    """The signed-in staff member, as resolved for the current request."""

    username: str
    role: str

    @property
    def permissions(self) -> frozenset[str]:
        return ROLE_PERMISSIONS.get(self.role, frozenset())

    def can(self, permission: str) -> bool:
        return permission in self.permissions


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    if stored_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, stored_hash)


def create_access_token(username: str, minutes: int | None = None) -> str:
    settings = get_auth_settings()
    lifetime = timedelta(minutes=settings.token_minutes if minutes is None else minutes)
    now = datetime.now(timezone.utc)
    claims = {
        "sub": username,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "nbf": now,
        "exp": now + lifetime,
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM,
                      headers={"typ": TOKEN_TYPE})


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify type, signature, algorithm, issuer, audience, not-before and
    expiry; return the claims. The algorithm, issuer and audience are this
    app's configuration, never read from the token itself."""
    try:
        if jwt.get_unverified_header(token).get("typ") != TOKEN_TYPE:
            raise InvalidToken("Wrong token type")
        claims = jwt.decode(
            token,
            get_auth_settings().secret_key,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": REQUIRED_CLAIMS, "strict_aud": True},
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidToken(str(exc)) from exc
    if not isinstance(claims["sub"], str) or not claims["sub"]:
        raise InvalidToken("Invalid subject")
    return claims


def csrf_token_for(claims: dict[str, Any]) -> str:
    key = get_auth_settings().secret_key.encode()
    return hmac.new(key, f"csrf:{claims['jti']}".encode(), hashlib.sha256).hexdigest()


def csrf_matches(claims: dict[str, Any], submitted: str | None) -> bool:
    return bool(submitted) and hmac.compare_digest(csrf_token_for(claims), submitted)
