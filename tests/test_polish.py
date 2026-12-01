"""Final polish: who-am-I endpoint, path id validation and a single
message on the "Not allowed" page."""

import pytest


# ---------- GET /auth/me ----------

@pytest.mark.parametrize("username, role, permissions", [
    ("marco", "desk", ["customers:read", "rentals:cancel", "rentals:create", "rentals:handover",
                        "rentals:read"]),
    ("luca", "yard", ["rentals:prepare", "rentals:read"]),
])
def test_me_shows_the_signed_in_identity_and_permissions(signed_in, username, role, permissions):
    response = signed_in(username).get("/auth/me")
    assert response.status_code == 200
    assert response.json() == {"username": username, "role": role, "permissions": permissions}


def test_me_without_a_token_is_401(anon):
    response = anon.get("/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_never_returns_password_or_email_fields(client):
    assert set(client.get("/auth/me").json()) == {"username", "role", "permissions"}


# ---------- path ids ----------

@pytest.mark.parametrize("path", ["/cars/0", "/cars/-5", "/customers/0", "/customers/-1"])
def test_ids_below_one_are_rejected_as_invalid_input(client, path):
    response = client.get(path)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][0] == "path"


@pytest.mark.parametrize("method", ["put", "delete"])
def test_writes_with_id_zero_are_rejected_before_the_service(client, method):
    body = {"make": "Fiat", "model": "500", "plate": "AG 1", "category": "compact",
            "parking_spot": "C1"} if method == "put" else None
    response = client.request(method, "/cars/0", json=body)
    assert response.status_code == 422


def test_unknown_but_valid_id_is_still_404(client):
    assert client.get("/cars/999").status_code == 404


# ---------- "Not allowed" page ----------

def test_not_allowed_page_gives_one_clear_message(signed_in):
    page = signed_in("luca").get("/new-rental")
    assert page.status_code == 403
    assert "Your role is not allowed to use this screen." in page.text
    assert "You are not allowed to do this" not in page.text
    assert "Nothing was changed." in page.text

