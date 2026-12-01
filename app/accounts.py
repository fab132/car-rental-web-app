"""Service layer for staff accounts: who is signing in, and with which role.

Pocket ID proves *who* someone is (a passkey for a verified email address).
Whether that person may use CityCar, and as which role, is decided here from
the local users table: an authenticated person without a local account gets
no access at all.
"""

from typing import Any

from app.errors import ConflictError
from app.repository import UserRepository
from app.security import ROLES, Principal, hash_password, verify_password

# NIST SP 800-63B (rev. 4) asks for at least 15 characters when a password is
# the only factor; Station Bar uses the same bound.
MIN_PASSWORD_LENGTH = 15
MAX_PASSWORD_LENGTH = 128


def _principal(record: dict[str, Any] | None) -> Principal | None:
    return Principal(record["username"], record["role"]) if record else None


class AccountService:
    def __init__(self, users: UserRepository):
        self.users = users

    def principal(self, username: str) -> Principal | None:
        return _principal(self.users.get(username))

    def authenticate(self, username: str, password: str) -> Principal | None:
        """Password sign-in. Passkey-only accounts have no password and always fail here."""
        record = self.users.get(username)
        stored_hash = record["password_hash"] if record else None
        if not verify_password(password, stored_hash):
            return None
        return _principal(record)

    def principal_for_identity(self, claims: dict[str, Any]) -> Principal | None:
        """Map the identity Pocket ID confirmed to a local account, by email."""
        email = claims.get("email")
        if not isinstance(email, str) or not email:
            return None
        # Only an email the provider states as verified counts; a missing claim
        # is refused like False, so an unverified address can never sign in.
        if claims.get("email_verified") is not True:
            return None
        return _principal(self.users.get_by_email(email))

    def create(self, username: str, role: str, email: str | None,
               password: str | None) -> Principal:
        if role not in ROLES:
            raise ConflictError(f"Unknown role {role}; use one of {', '.join(ROLES)}")
        if self.users.get(username):
            raise ConflictError(f"Username {username} already exists")
        if email and self.users.get_by_email(email):
            raise ConflictError(f"Email {email} already belongs to another account")
        if not email and not password:
            raise ConflictError("An account needs a password, an email for passkey sign-in, or both")
        if password and not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            raise ConflictError(f"The password needs at least {MIN_PASSWORD_LENGTH} "
                                f"and at most {MAX_PASSWORD_LENGTH} characters")
        record = self.users.add({
            "username": username,
            "role": role,
            "email": email.lower() if email else None,
            "password_hash": hash_password(password) if password else None,
        })
        return _principal(record)
