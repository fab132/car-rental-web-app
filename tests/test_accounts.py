"""Account rules (scripts/create_user.py uses these) and the startup check
that refuses to run without a proper secret key."""

import pytest
from sqlalchemy.orm import sessionmaker

from app.accounts import AccountService
from app.database import make_engine
from app.errors import ConflictError
from app.repository import UserRepository
from app.settings import load_auth_settings


@pytest.fixture
def accounts():
    engine = make_engine("sqlite://")
    session = sessionmaker(bind=engine)()
    yield AccountService(UserRepository(session))
    session.close()
    engine.dispose()


def test_created_account_can_sign_in_with_its_password(accounts):
    accounts.create("marco", "desk", "Marco@CityCar.test", "long-enough-password")
    principal = accounts.authenticate("marco", "long-enough-password")
    assert principal is not None and principal.role == "desk"


def test_password_is_stored_only_as_hash(accounts):
    accounts.create("marco", "desk", None, "long-enough-password")
    stored = accounts.users.get("marco")["password_hash"]
    assert "long-enough-password" not in stored
    assert stored.startswith("$argon2")


def test_email_is_matched_without_case(accounts):
    accounts.create("pia", "yard", "Pia@CityCar.test", None)
    claims = {"email": "pia@citycar.TEST", "email_verified": True}
    assert accounts.principal_for_identity(claims).username == "pia"


@pytest.mark.parametrize("username, role, email, password, message", [
    ("eve", "owner", None, "long-enough-password", "Unknown role owner"),
    ("marco", "yard", None, "long-enough-password", "Username marco already exists"),
    ("eve", "yard", "marco@citycar.test", None, "already belongs to another account"),
    ("eve", "yard", None, None, "needs a password, an email"),
])
def test_invalid_account_is_rejected(accounts, username, role, email, password, message):
    accounts.create("marco", "desk", "marco@citycar.test", "long-enough-password")
    with pytest.raises(ConflictError, match=message):
        accounts.create(username, role, email, password)


@pytest.mark.parametrize("value", ["", "too-short"])
def test_app_refuses_to_start_without_a_strong_secret(monkeypatch, value):
    monkeypatch.setenv("CARRENTAL_SECRET_KEY", value)
    with pytest.raises(RuntimeError, match="CARRENTAL_SECRET_KEY"):
        load_auth_settings()


def test_passkey_sign_in_is_off_without_pocketid_settings(monkeypatch):
    monkeypatch.delenv("POCKETID_CLIENT_ID")
    assert load_auth_settings().pocketid_enabled is False


def test_public_url_and_secure_cookie_are_read_for_railway(monkeypatch):
    monkeypatch.setenv("CARRENTAL_PUBLIC_URL", "https://citycar.up.railway.app/")
    monkeypatch.setenv("CARRENTAL_COOKIE_SECURE", "true")
    settings = load_auth_settings()
    assert settings.public_url == "https://citycar.up.railway.app"
    assert settings.cookie_secure is True
