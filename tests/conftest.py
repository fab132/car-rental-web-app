"""Every test gets a fresh in-memory SQLite database, seeded from
data/examples/ plus fictional staff accounts, so tests never touch the
production database and never depend on each other.

Fixtures:
- anon: a visitor without credentials.
- client: the admin, signed in with a browser cookie and a Bearer token, so
  existing tests can use every page and API route. client.csrf holds the form
  token that state-changing pages require.
- signed_in(username): any other staff account, signed in the same way.
"""

import json
import os

# Settings are read when the app is imported, so set them first.
# Fictional values for tests only; real values come from the environment.
os.environ["CARRENTAL_SECRET_KEY"] = "test-only-secret-key-0123456789-abcdefghijklmnop"
os.environ["POCKETID_ISSUER"] = "http://pocketid.test"
os.environ["POCKETID_CLIENT_ID"] = "citycar-test"
os.environ["POCKETID_CLIENT_SECRET"] = "test-only-client-secret"
os.environ.pop("CARRENTAL_PUBLIC_URL", None)
os.environ.pop("CARRENTAL_COOKIE_SECURE", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import make_engine  # noqa: E402
from app.dependencies import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.orm_models import CarRow, CustomerRow, RentalRow, UserRow  # noqa: E402
from app.rate_limit import LoginLimiter, status_limiter  # noqa: E402
from app.security import COOKIE_NAME, csrf_token_for, decode_access_token, hash_password  # noqa: E402
from app.settings import EXAMPLES_DIR  # noqa: E402

TEST_PASSWORD = "fictional-test-password"

# username -> (role, email, has a password?)
STAFF = {
    "marco": ("desk", "marco@citycar.test", True),
    "luca": ("yard", "luca@citycar.test", True),
    "admin": ("admin", "admin@citycar.test", True),
    "pia": ("yard", "pia@citycar.test", False),  # passkey-only (Pocket ID)
}

_PASSWORD_HASH = hash_password(TEST_PASSWORD)  # hashing is slow; do it once


def _make_test_engine():
    # Same connection setup as the app (foreign keys, BEGIN IMMEDIATE).
    # StaticPool reuses one connection so the in-memory database persists
    # across all sessions within the same test.
    return make_engine("sqlite://", poolclass=StaticPool)


def _seed(session) -> None:
    cars = json.loads((EXAMPLES_DIR / "cars.json").read_text(encoding="utf-8"))
    customers = json.loads((EXAMPLES_DIR / "customers.json").read_text(encoding="utf-8"))
    rentals = json.loads((EXAMPLES_DIR / "rentals.json").read_text(encoding="utf-8"))
    for c in cars:
        session.add(CarRow(**c))
    for c in customers:
        session.add(CustomerRow(**c))
    for r in rentals:
        session.add(RentalRow(**r))
    for username, (role, email, has_password) in STAFF.items():
        session.add(UserRow(username=username, role=role, email=email,
                            password_hash=_PASSWORD_HASH if has_password else None))
    session.commit()


def sign_in(client: TestClient, username: str) -> TestClient:
    """Sign in through the login form and the token endpoint, as a user would."""
    page = client.post("/login", data={"username": username, "password": TEST_PASSWORD},
                       follow_redirects=False)
    assert page.status_code == 303, page.text
    token = client.post("/auth/token", data={"username": username, "password": TEST_PASSWORD})
    assert token.status_code == 200, token.text
    client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
    client.csrf = csrf_token_for(decode_access_token(client.cookies[COOKIE_NAME]))
    return client


@pytest.fixture
def anon():
    engine = _make_test_engine()
    TestSession = sessionmaker(autocommit=False, autoflush=True, bind=engine)

    seed_db = TestSession()
    _seed(seed_db)
    seed_db.close()

    def override_session():
        db = TestSession()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_session] = override_session
    app.state.login_limiter = LoginLimiter()  # failed sign-ins never carry over between tests
    app.state.status_limiter = status_limiter()  # nor do failed status lookups
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def signed_in(anon):
    """Factory: signed_in("luca") returns a separate client signed in as luca."""
    def _signed_in(username: str) -> TestClient:
        return sign_in(TestClient(app), username)
    return _signed_in


@pytest.fixture
def client(anon):
    # A separate client, so a test can use anon and client side by side.
    return sign_in(TestClient(app), "admin")


@pytest.fixture
def rental_body():
    # Tom Meier rents the estate car, which is free on these dates in the example data.
    return {
        "customer_id": 2,
        "car_id": 3,
        "pickup_date": "2026-09-24",
        "return_date": "2026-09-27",
        "pickup_time": "11:00",
    }
