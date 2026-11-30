#!/usr/bin/env python3
"""Create a staff account in the database the app uses (CARRENTAL_DB_URL).

    python scripts/create_user.py marco desk --email marco@example.com
        asks for a password; marco can sign in with the password or,
        if Pocket ID is configured, with a passkey for that email.

    python scripts/create_user.py pia yard --email pia@example.com --passkey-only
        no password; pia signs in only with a passkey through Pocket ID.

Roles: desk (Marco), yard (Luca), admin. The password is typed in, never
passed on the command line, so it does not end up in the shell history.
"""

import argparse
import getpass
import sys
from pathlib import Path

# Allow running from the project root without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.accounts import AccountService  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.errors import ConflictError  # noqa: E402
from app.repository import UserRepository  # noqa: E402
from app.security import ROLES  # noqa: E402

MIN_PASSWORD_LENGTH = 12


def _ask_password() -> str:
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"The password needs at least {MIN_PASSWORD_LENGTH} characters.")
    if getpass.getpass("Repeat password: ") != password:
        sys.exit("The passwords do not match.")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a CityCar staff account.")
    parser.add_argument("username")
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("--email", help="email of the person's Pocket ID account")
    parser.add_argument("--passkey-only", action="store_true",
                        help="no password; sign in only with a passkey (needs --email)")
    args = parser.parse_args()

    if args.passkey_only and not args.email:
        sys.exit("--passkey-only needs --email, so Pocket ID can match the account.")
    password = None if args.passkey_only else _ask_password()

    session = SessionLocal()
    try:
        principal = AccountService(UserRepository(session)).create(
            args.username, args.role, args.email, password)
        session.commit()
    except ConflictError as exc:
        session.rollback()
        sys.exit(exc.message)
    finally:
        session.close()
    print(f"Created {principal.username} with role {principal.role}.")


if __name__ == "__main__":
    main()
