"""Customer status page (decision of the 16.11 coaching): Nina sees her
rental only with the rental number AND her last name, so guessing the
sequential rental number alone shows nothing."""

import pytest

NOT_FOUND = "No rental matches this rental number and last name."


def _check(anon, rental_number: str, last_name: str):
    return anon.post("/status", data={"rental_number": rental_number, "last_name": last_name})


@pytest.mark.parametrize("rental_number, last_name", [
    ("R-104", "Keller"),
    (" r-104 ", "  keller "),   # spaces and capitals do not matter
    ("R-104", "KELLER"),
])
def test_number_and_matching_last_name_show_the_status(anon, rental_number, last_name):
    response = _check(anon, rental_number, last_name)
    assert response.status_code == 200
    assert "Rental R-104" in response.text
    assert "Your car is waiting at the pickup area" in response.text


@pytest.mark.parametrize("rental_number, last_name", [
    pytest.param("R-104", "Meier", id="another customer's name"),
    pytest.param("R-104", "Nina", id="first name only"),
    pytest.param("R-104", "eller", id="part of the name"),
    pytest.param("R-999", "Keller", id="unknown number"),
])
def test_wrong_number_or_name_gives_one_message_and_no_details(anon, rental_number, last_name):
    response = _check(anon, rental_number, last_name)
    assert response.status_code == 200
    assert NOT_FOUND in response.text
    assert "VW Golf" not in response.text
    assert "Ready" not in response.text


def test_full_name_is_also_accepted(anon):
    assert "Rental R-104" in _check(anon, "R-104", "Nina Keller").text


def test_last_names_with_several_words_match_the_end_of_the_name(anon, client):
    created = client.post("/customers", json={"name": "Lea van der Berg",
                                              "licence_number": "CH 5550001"}).json()
    rental = client.post("/rentals", json={
        "customer_id": created["customer_id"], "car_id": 3, "pickup_date": "2026-12-10",
        "return_date": "2026-12-12", "pickup_time": "09:00"}).json()
    assert f"Rental {rental['rental_number']}" in _check(anon, rental["rental_number"], "van der Berg").text
    assert NOT_FOUND in _check(anon, rental["rental_number"], "der").text


@pytest.mark.parametrize("data, message", [
    ({"rental_number": " ", "last_name": "Keller"}, "Enter the rental number from your confirmation."),
    ({"rental_number": "R-104", "last_name": " "}, "Enter your last name."),
    ({}, "Enter the rental number from your confirmation."),
])
def test_missing_fields_show_a_message(anon, data, message):
    response = anon.post("/status", data=data)
    assert response.status_code == 200
    assert message in response.text


def test_rental_number_alone_in_the_address_shows_no_status(anon):
    response = anon.get("/status/R-104")
    assert response.status_code == 200
    assert "Your car is waiting" not in response.text
    assert 'value="R-104"' in response.text          # number prefilled from the confirmation link
    assert 'name="last_name"' in response.text


def test_result_page_is_not_indexed(anon):
    assert '<meta name="robots" content="noindex">' in _check(anon, "R-104", "Keller").text


def test_refresh_asks_again_with_both_fields(anon):
    page = _check(anon, "R-105", "Meier").text
    assert 'name="last_name" value="Meier"' in page
    assert 'href="/status/R-105"' not in page
