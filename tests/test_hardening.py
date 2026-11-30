"""Hardening aligned with the Station Bar reference: failed-login limit,
security headers, no caching of credentials, password length and stricter
JWT checks."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy.orm import sessionmaker

from app.accounts import MIN_PASSWORD_LENGTH, AccountService
from app.database import make_engine
from app.errors import ConflictError
from app.repository import UserRepository
from app.headers import security_headers
from app.rate_limit import LoginAttempts
from app.security import create_access_token
from tests.conftest import TEST_PASSWORD

SECRET = "test-only-secret-key-0123456789-abcdefghijklmnop"


def _fail_login(anon, username: str, times: int) -> None:
    for _ in range(times):
        anon.post("/login", data={"username": username, "password": "wrong"})


# ---------- 1. failed-login limit ----------

def test_five_failed_logins_block_the_sixth_attempt_even_with_the_right_password(anon):
    _fail_login(anon, "marco", 5)
    response = anon.post("/login", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.status_code == 429
    assert "Too many attempts" in response.text
    assert "citycar_token" not in anon.cookies


def test_the_limit_counts_per_username(anon):
    _fail_login(anon, "marco", 5)
    response = anon.post("/login", data={"username": "luca", "password": TEST_PASSWORD},
                         follow_redirects=False)
    assert response.status_code == 303


def test_the_limit_ignores_capitals_and_spaces_in_the_username(anon):
    _fail_login(anon, " MARCO ", 5)
    response = anon.post("/login", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.status_code == 429


def test_token_endpoint_shares_the_limit_and_says_when_to_retry(anon):
    _fail_login(anon, "marco", 5)
    response = anon.post("/auth/token", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


def test_a_successful_login_resets_the_count(anon):
    _fail_login(anon, "marco", 4)
    anon.post("/login", data={"username": "marco", "password": TEST_PASSWORD})
    _fail_login(anon, "marco", 4)
    response = anon.post("/auth/token", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.status_code == 200


def test_the_block_ends_after_the_waiting_time():
    now = [1000.0]
    attempts = LoginAttempts(clock=lambda: now[0])
    for _ in range(5):
        attempts = attempts.with_failure("marco")
    assert attempts.blocked("marco")
    now[0] += 61
    assert not attempts.blocked("marco")


# ---------- 2 and 3. security headers, no caching ----------

@pytest.mark.parametrize("path", ["/", "/login", "/status", "/health"])
def test_responses_carry_security_headers(anon, path):
    headers = anon.get(path).headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"
    csp = headers["content-security-policy"]
    assert "script-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp


def test_policy_allows_the_stylesheets_and_fonts_the_pages_load(anon):
    csp = anon.get("/").headers["content-security-policy"]
    assert "https://cdn.jsdelivr.net" in csp
    assert "https://fonts.googleapis.com" in csp
    assert "https://fonts.gstatic.com" in csp


def test_swagger_ui_keeps_working(anon):
    response = anon.get("/docs")
    assert response.status_code == 200
    assert "script-src 'none'" not in response.headers["content-security-policy"]


def test_static_files_may_be_cached(anon):
    assert "cache-control" not in anon.get("/static/css/styles.css").headers


def test_token_response_is_never_cached(anon):
    response = anon.post("/auth/token", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"


def test_https_deployments_also_send_hsts():
    assert "Strict-Transport-Security" in security_headers("/", https=True)
    assert "Strict-Transport-Security" not in security_headers("/", https=False)


# ---------- 4. password length ----------

def test_passwords_shorter_than_the_minimum_are_rejected():
    engine = make_engine("sqlite://")
    accounts = AccountService(UserRepository(sessionmaker(bind=engine)()))
    assert MIN_PASSWORD_LENGTH == 15
    with pytest.raises(ConflictError, match="at least 15 and at most 128 characters"):
        accounts.create("eve", "yard", None, "x" * 14)
    assert accounts.create("eve", "yard", None, "x" * 15).username == "eve"
    engine.dispose()


# ---------- 5. stricter token checks ----------

def _forge(**overrides) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": "admin", "iss": "citycar-rental", "aud": "citycar-rental",
              "iat": now, "nbf": now, "exp": now + timedelta(minutes=5), "jti": "x"}
    headers = overrides.pop("headers", {"typ": "at+jwt"})
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, SECRET, algorithm="HS256", headers=headers)


def test_issued_tokens_are_typed_access_tokens_with_not_before():
    token = create_access_token("admin")
    assert jwt.get_unverified_header(token)["typ"] == "at+jwt"
    assert "nbf" in jwt.decode(token, options={"verify_signature": False})


@pytest.mark.parametrize("token", [
    pytest.param(_forge(headers={"typ": "JWT"}), id="wrong token type"),
    pytest.param(_forge(nbf=None), id="no not-before"),
    pytest.param(_forge(nbf=datetime.now(timezone.utc) + timedelta(minutes=10)), id="not yet valid"),
])
def test_tokens_failing_the_stricter_checks_are_rejected(anon, token):
    response = anon.get("/rentals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_a_correct_token_with_all_checks_is_accepted(anon):
    response = anon.get("/rentals", headers={"Authorization": f"Bearer {_forge()}"})
    assert response.status_code == 200
