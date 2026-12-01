"""Authentication and access checks.

For each protected operation: the permitted case, the missing-credential case
and the denied case, and for every rejection a check that nothing was stored.
Pocket ID (passkeys) is replaced by a stand-in, because the tests must run
without the provider; the mapping to a local account and the app's own token
are real.
"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from authlib.integrations.starlette_client import OAuthError

from app import oidc
from app.security import COOKIE_NAME, create_access_token
from tests.conftest import TEST_PASSWORD

NEW_CAR = {"make": "Fiat", "model": "500", "plate": "AG 999 999",
           "category": "compact", "parking_spot": "C1"}


def _status_of(client, rental_number: str) -> str:
    return client.get(f"/rentals/{rental_number}").json()["status"]


# ---------- API: Bearer token ----------

def test_api_without_token_returns_401_with_bearer_challenge(anon):
    response = anon.get("/rentals")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_api_with_malformed_token_returns_401(anon):
    response = anon.get("/rentals", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_api_with_expired_token_returns_401(anon):
    token = create_access_token("admin", minutes=-1)
    response = anon.get("/rentals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_api_with_token_signed_by_another_key_returns_401(anon):
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": "admin", "iss": "citycar-rental", "aud": "citycar-rental",
                         "iat": now, "exp": now + timedelta(minutes=5), "jti": "x"},
                        "attacker-key-attacker-key-attacker-key", algorithm="HS256")
    response = anon.get("/rentals", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_api_with_token_for_unknown_account_returns_401(anon):
    token = create_access_token("ghost")
    response = anon.get("/rentals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_token_endpoint_issues_bearer_token_for_valid_password(anon):
    response = anon.post("/auth/token", data={"username": "marco", "password": TEST_PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


@pytest.mark.parametrize("username, password", [
    ("marco", "wrong-password"),
    ("nobody", TEST_PASSWORD),
    ("pia", TEST_PASSWORD),  # passkey-only account has no password
])
def test_token_endpoint_rejects_bad_credentials(anon, username, password):
    response = anon.post("/auth/token", data={"username": username, "password": password})
    assert response.status_code == 401
    assert "access_token" not in response.json()


def test_desk_can_read_rentals_via_api(signed_in):
    marco = signed_in("marco")
    assert marco.get("/rentals").status_code == 200


def test_desk_cannot_create_car_via_api_and_nothing_is_stored(signed_in, client):
    marco = signed_in("marco")
    response = marco.post("/cars", json=NEW_CAR)
    assert response.status_code == 403
    assert len(client.get("/cars").json()) == 5


def test_yard_cannot_delete_rental_via_api_and_rental_remains(signed_in, client):
    luca = signed_in("luca")
    response = luca.delete("/rentals/R-105")
    assert response.status_code == 403
    assert client.get("/rentals/R-105").status_code == 200


def test_yard_cannot_read_customer_data_via_api(signed_in):
    luca = signed_in("luca")
    assert luca.get("/customers").status_code == 403


def test_admin_can_create_car_via_api(client):
    assert client.post("/cars", json=NEW_CAR).status_code == 201


def test_health_stays_public(anon):
    assert anon.get("/health").status_code == 200


def test_openapi_declares_bearer_security(anon):
    schema = anon.get("/openapi.json").json()
    schemes = schema["components"]["securitySchemes"]
    assert any(s["type"] == "oauth2" for s in schemes.values())
    assert "/auth/token" in schema["paths"]


# ---------- pages: login, cookie, redirects ----------

@pytest.mark.parametrize("path", ["/overview", "/queue", "/queue/R-105", "/new-rental"])
def test_staff_page_redirects_visitor_to_login(anon, path):
    response = anon.get(path, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == f"/login?next={path}"


@pytest.mark.parametrize("path", ["/", "/status", "/status/R-104", "/login"])
def test_public_pages_need_no_login(anon, path):
    assert anon.get(path).status_code == 200


def test_home_for_visitor_offers_status_and_sign_in_only(anon):
    page = anon.get("/").text
    assert 'href="/status"' in page
    assert 'href="/login"' in page
    assert 'href="/overview"' not in page


def test_password_login_sets_protected_cookie_and_redirects(anon):
    response = anon.post("/login", data={"username": "marco", "password": TEST_PASSWORD},
                         follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE_NAME}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie


def test_wrong_password_shows_error_and_sets_no_cookie(anon):
    response = anon.post("/login", data={"username": "marco", "password": "wrong"})
    assert response.status_code == 401
    assert "Wrong username or password." in response.text
    assert COOKIE_NAME not in anon.cookies


@pytest.mark.parametrize("next_path, expected", [
    ("/queue", "/queue"),
    ("https://evil.example/", "/"),
    ("//evil.example/", "/"),
    ("/\\evil.example", "/"),
])
def test_login_only_redirects_to_own_pages(anon, next_path, expected):
    response = anon.post("/login", data={"username": "luca", "password": TEST_PASSWORD,
                                         "next": next_path}, follow_redirects=False)
    assert response.headers["location"] == expected


def test_navigation_shows_only_permitted_screens(signed_in):
    page = signed_in("luca").get("/").text
    assert 'href="/queue"' in page
    assert 'href="/new-rental"' not in page
    assert 'href="/overview"' not in page


def test_logout_clears_cookie(signed_in):
    luca = signed_in("luca")
    response = luca.post("/logout", data={"csrf": luca.csrf}, follow_redirects=False)
    assert response.status_code == 303
    assert COOKIE_NAME not in luca.cookies
    assert luca.get("/queue", follow_redirects=False).status_code == 303


# ---------- pages: permissions and CSRF on state-changing forms ----------

def test_yard_gets_403_on_new_rental_page(signed_in):
    response = signed_in("luca").get("/new-rental")
    assert response.status_code == 403
    assert "not allowed" in response.text


def test_yard_cannot_hand_over_and_status_is_unchanged(signed_in, client):
    luca = signed_in("luca")
    response = luca.post("/overview/R-104/handover", data={"csrf": luca.csrf})
    assert response.status_code == 403
    assert _status_of(client, "R-104") == "ready"


def test_desk_cannot_mark_ready_and_status_is_unchanged(signed_in, client):
    marco = signed_in("marco")
    response = marco.post("/queue/R-105/ready", data={"csrf": marco.csrf})
    assert response.status_code == 403
    assert _status_of(client, "R-105") == "requested"


def test_desk_can_hand_over_ready_rental(signed_in, client):
    marco = signed_in("marco")
    response = marco.post("/overview/R-104/handover", data={"csrf": marco.csrf})
    assert "R-104 handed over" in response.text
    assert _status_of(client, "R-104") == "handed_over"


@pytest.mark.parametrize("form", [{}, {"csrf": "forged-token"}])
def test_form_without_valid_csrf_token_is_rejected_and_changes_nothing(signed_in, client, form):
    marco = signed_in("marco")
    response = marco.post("/overview/R-104/handover", data=form)
    assert response.status_code == 403
    assert _status_of(client, "R-104") == "ready"


def test_csrf_token_of_another_user_is_rejected(signed_in, client):
    marco, admin_csrf = signed_in("marco"), client.csrf
    response = marco.post("/overview/R-104/handover", data={"csrf": admin_csrf})
    assert response.status_code == 403
    assert _status_of(client, "R-104") == "ready"


def test_visitor_form_post_redirects_to_login_and_changes_nothing(anon, client):
    response = anon.post("/queue/R-105/ready", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")
    assert _status_of(client, "R-105") == "requested"


# ---------- passkey sign-in through Pocket ID (OIDC) ----------

POCKETID_METADATA = {
    "issuer": "http://pocketid.test",
    "authorization_endpoint": "http://pocketid.test/authorize",
    "token_endpoint": "http://pocketid.test/api/oidc/token",
    "jwks_uri": "http://pocketid.test/.well-known/jwks.json",
}


@pytest.fixture
def pocketid(monkeypatch):
    """The registered Pocket ID client with its network calls replaced."""
    provider = oidc.get_client()

    async def load_metadata():
        provider.server_metadata.update(POCKETID_METADATA)
        return provider.server_metadata

    monkeypatch.setattr(provider, "load_server_metadata", load_metadata)

    def returns(claims=None, error=None):
        async def authorize_access_token(request, **kwargs):
            if error:
                raise error
            return {"access_token": "pocketid-access", "userinfo": claims}
        monkeypatch.setattr(provider, "authorize_access_token", authorize_access_token)
    return returns


def test_login_page_offers_passkey_sign_in(anon):
    page = anon.get("/login").text
    assert "Sign in with a passkey" in page
    assert 'href="/login/passkey' in page


def test_passkey_sign_in_redirects_to_pocketid_with_pkce(anon, pocketid):
    response = anon.get("/login/passkey", follow_redirects=False)
    location = response.headers["location"]
    assert response.status_code == 302
    assert location.startswith("http://pocketid.test/authorize?")
    assert "code_challenge_method=S256" in location
    assert "code_challenge=" in location
    assert "state=" in location
    assert "redirect_uri=http%3A%2F%2Ftestserver%2Fauth%2Fcallback" in location


def test_passkey_callback_signs_in_mapped_local_account(anon, pocketid):
    pocketid(claims={"sub": "pocket-123", "email": "PIA@citycar.test", "email_verified": True})
    response = anon.get("/auth/callback", follow_redirects=False)
    assert response.status_code == 303
    assert COOKIE_NAME in anon.cookies
    assert anon.get("/queue").status_code == 200  # pia is yard staff
    assert anon.get("/new-rental").status_code == 403


@pytest.mark.parametrize("claims", [
    {"sub": "pocket-9", "email": "stranger@example.com", "email_verified": True},
    {"sub": "pocket-9", "email": "pia@citycar.test", "email_verified": False},
    {"sub": "pocket-9", "email": "pia@citycar.test"},  # verification not stated: refuse too
    {"sub": "pocket-9"},
])
def test_passkey_callback_without_matching_account_is_denied(anon, pocketid, claims):
    pocketid(claims=claims)
    response = anon.get("/auth/callback")
    assert response.status_code == 403
    assert "no CityCar staff account" in response.text
    assert COOKIE_NAME not in anon.cookies


def test_passkey_callback_with_provider_error_shows_message(anon, pocketid):
    pocketid(error=OAuthError(error="access_denied"))
    response = anon.get("/auth/callback")
    assert response.status_code == 400
    assert "Passkey sign-in did not complete" in response.text
    assert COOKIE_NAME not in anon.cookies
