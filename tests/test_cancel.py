"""Rule 10: Marco cancels a rental before the keys are handed over.

A cancelled rental is kept, so its number is never reused and the customer
still sees what happened; its car is free again for that period. Sample data:
R-104 is ready (car 1), R-105 is requested (car 2), R-101 is handed over.
"""

import pytest

R105_AGAIN = {"customer_id": 1, "car_id": 2, "pickup_date": "2026-09-24",
              "return_date": "2026-09-25", "pickup_time": "11:00"}


def _status_of(client, rental_number: str) -> str:
    return client.get(f"/rentals/{rental_number}").json()["status"]


# ---------- API ----------

@pytest.mark.parametrize("rental_number", ["R-105", "R-104"])   # requested, ready
def test_desk_cancels_requested_or_ready_rental_via_api(signed_in, client, rental_number):
    response = signed_in("marco").post(f"/rentals/{rental_number}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert _status_of(client, rental_number) == "cancelled"


@pytest.mark.parametrize("rental_number, message", [
    ("R-101", "R-101 is handed over and cannot be cancelled"),
    ("R-999", "Rental R-999 not found"),
])
def test_handed_over_or_unknown_rental_cannot_be_cancelled(client, rental_number, message):
    response = client.post(f"/rentals/{rental_number}/cancel")
    assert response.status_code == (409 if rental_number == "R-101" else 404)
    assert message in response.json()["detail"]


def test_cancelled_rental_is_final(client):
    client.post("/rentals/R-105/cancel")
    again = client.post("/rentals/R-105/cancel")
    assert again.status_code == 409
    assert "is cancelled" in again.json()["detail"]
    rental = client.get("/rentals/R-105").json()
    body = {k: rental[k] for k in R105_AGAIN}   # same fields, set back to requested
    put = client.put("/rentals/R-105", json={**body, "status": "requested"})
    assert put.status_code == 409
    assert _status_of(client, "R-105") == "cancelled"


def test_yard_cannot_cancel_and_rental_is_unchanged(signed_in, client):
    assert signed_in("luca").post("/rentals/R-105/cancel").status_code == 403
    assert _status_of(client, "R-105") == "requested"


def test_cancel_without_token_is_401(anon, client):
    assert anon.post("/rentals/R-105/cancel").status_code == 401
    assert _status_of(client, "R-105") == "requested"


# ---------- the car is free again ----------

def test_cancelled_rental_frees_its_car(client):
    assert client.post("/rentals", json=R105_AGAIN).status_code == 409   # car 2 taken by R-105
    client.post("/rentals/R-105/cancel")
    free = client.get("/cars/available", params={"pickup_date": "2026-09-24",
                                                 "return_date": "2026-09-25"}).json()
    assert 2 in [c["car_id"] for c in free["cars"]]
    assert client.post("/rentals", json=R105_AGAIN).status_code == 201


def test_cancelled_rental_leaves_the_yard_queue(client):
    client.post("/rentals/R-105/cancel")
    queue = client.get("/rentals", params={"status": "requested"}).json()
    assert "R-105" not in [r["rental_number"] for r in queue]


# ---------- rental numbers are never reused ----------

def test_number_of_a_deleted_rental_is_not_issued_again(client):
    first = client.post("/rentals", json={**R105_AGAIN, "pickup_date": "2027-01-10",
                                          "return_date": "2027-01-12"}).json()["rental_number"]
    assert client.delete(f"/rentals/{first}").status_code == 204
    second = client.post("/rentals", json={**R105_AGAIN, "pickup_date": "2027-01-10",
                                           "return_date": "2027-01-12"}).json()["rental_number"]
    assert second != first
    assert int(second.split("-")[1]) == int(first.split("-")[1]) + 1


# ---------- screens ----------

def test_overview_offers_cancel_only_for_open_rentals(signed_in):
    page = signed_in("marco").get("/overview").text
    assert 'href="/overview/R-105/cancel"' in page   # requested
    assert 'href="/overview/R-104/cancel"' in page   # ready
    assert 'href="/overview/R-101/cancel"' not in page   # handed over


def test_cancel_asks_for_confirmation_first(signed_in, client):
    page = signed_in("marco").get("/overview/R-105/cancel")
    assert page.status_code == 200
    assert "Cancel rental R-105?" in page.text
    assert "This cannot be undone" in page.text
    assert _status_of(client, "R-105") == "requested"   # looking changes nothing


def test_desk_cancels_on_the_screen(signed_in, client):
    marco = signed_in("marco")
    response = marco.post("/overview/R-105/cancel", data={"csrf": marco.csrf})
    assert "R-105 cancelled; the car is free again" in response.text
    assert _status_of(client, "R-105") == "cancelled"


def test_cancelling_a_handed_over_rental_on_the_screen_shows_an_error(signed_in, client):
    marco = signed_in("marco")
    assert "cannot be cancelled" in marco.get("/overview/R-101/cancel").text
    response = marco.post("/overview/R-101/cancel", data={"csrf": marco.csrf})
    assert "R-101 is handed over and cannot be cancelled" in response.text
    assert _status_of(client, "R-101") == "handed_over"


@pytest.mark.parametrize("form", [{}, {"csrf": "forged-token"}])
def test_cancel_form_without_valid_csrf_is_rejected(signed_in, client, form):
    response = signed_in("marco").post("/overview/R-105/cancel", data=form)
    assert response.status_code == 403
    assert _status_of(client, "R-105") == "requested"


def test_yard_cannot_open_or_post_cancel(signed_in, client):
    luca = signed_in("luca")
    assert luca.get("/overview/R-105/cancel").status_code == 403
    assert luca.post("/overview/R-105/cancel", data={"csrf": luca.csrf}).status_code == 403
    assert _status_of(client, "R-105") == "requested"


def test_visitor_is_sent_to_login(anon):
    response = anon.get("/overview/R-105/cancel", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")


def test_yard_cannot_mark_a_cancelled_rental_ready(signed_in, client):
    client.post("/rentals/R-105/cancel")
    luca = signed_in("luca")
    response = luca.post("/queue/R-105/ready", data={"csrf": luca.csrf})
    assert "R-105 is cancelled and cannot change" in response.text
    assert _status_of(client, "R-105") == "cancelled"


# ---------- customer status page ----------

def test_customer_sees_the_cancellation(anon, client):
    client.post("/rentals/R-105/cancel")
    page = anon.post("/status", data={"rental_number": "R-105", "last_name": "Meier"}).text
    assert "Cancelled" in page
    assert "This rental was cancelled" in page
    assert "Refresh status" not in page
