"""Customer status page (decision of the 16.11 coaching): Nina sees her
rental only with the rental number AND her last name, so guessing the
sequential rental number alone shows nothing."""

import pytest

from app.rate_limit import status_limiter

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


# ---- attempt limit: 5 failed lookups per rental number and per last name in 15 minutes ----

TOO_MANY = "Too many attempts with this rental number or last name."


def _fail(anon, times: int, rental_number: str = "R-104", last_names=None, numbers=None):
    for i in range(times):
        number = numbers[i] if numbers else rental_number
        name = last_names[i] if last_names else f"Wrong{i}"
        assert NOT_FOUND in _check(anon, number, name).text


def _assert_blocked(response):
    assert response.status_code == 429
    assert TOO_MANY in response.text
    assert "Your car is waiting" not in response.text
    assert "VW Golf" not in response.text


def test_four_mistakes_still_allow_the_right_name(anon):
    _fail(anon, 4)
    assert "Rental R-104" in _check(anon, "R-104", "Keller").text


def test_guessing_names_for_one_number_is_stopped(anon):
    _fail(anon, 5)
    _assert_blocked(_check(anon, "R-104", "Keller"))   # even the right name shows nothing now


def test_trying_numbers_with_one_name_is_stopped(anon):
    _fail(anon, 5, last_names=["Keller"] * 5, numbers=[f"R-2{i:02d}" for i in range(5)])
    _assert_blocked(_check(anon, "R-104", "Keller"))


def test_words_in_front_of_the_name_share_its_count(anon):
    _fail(anon, 5, last_names=[f"x{i} Keller" for i in range(5)],
          numbers=[f"R-2{i:02d}" for i in range(5)])
    _assert_blocked(_check(anon, "R-104", "Keller"))


def test_other_customers_are_not_blocked(anon):
    _fail(anon, 5)
    assert "Rental R-105" in _check(anon, "R-105", "Meier").text


def test_block_ends_after_15_minutes(anon):
    now = [0.0]
    anon.app.state.status_limiter = status_limiter(clock=lambda: now[0])
    _fail(anon, 5)
    _assert_blocked(_check(anon, "R-104", "Keller"))
    now[0] += 15 * 60 + 1
    assert "Rental R-104" in _check(anon, "R-104", "Keller").text


def test_empty_fields_and_successful_lookups_do_not_count(anon):
    for _ in range(6):
        anon.post("/status", data={"rental_number": "R-104", "last_name": " "})
        assert "Rental R-104" in _check(anon, "R-104", "Keller").text   # e.g. pressing Refresh
    _fail(anon, 4)
    assert "Rental R-104" in _check(anon, "R-104", "Keller").text


# ---- input length (security test 11.12: unbounded fields filled the attempt counter's memory) ----

TOO_LONG = "Check the rental number and last name; one of them is too long."


@pytest.mark.parametrize("rental_number, last_name", [
    ("R-" + "1" * 19, "Keller"),   # 21 characters, the form allows 20
    ("R-104", "K" * 81),           # the form allows 80
    ("R-104", "A" * 900_000),      # just under the server's form-field limit
])
def test_too_long_input_is_refused_with_a_message(anon, rental_number, last_name):
    response = _check(anon, rental_number, last_name)
    assert response.status_code == 400
    assert TOO_LONG in response.text
    assert "Ready" not in response.text


def test_too_long_input_is_not_kept_in_the_attempt_counter(anon):
    for i in range(10):
        _check(anon, f"R-{i}", "A" * 100_000)
    counted = anon.app.state.status_limiter._attempts.failures
    assert counted == {}


def test_too_long_input_is_shortened_when_shown_again(anon):
    page = _check(anon, "R-104", "K" * 5000).text
    assert "K" * 81 not in page


def test_longest_allowed_input_still_works(anon):
    response = _check(anon, "R-104", "Keller")
    assert response.status_code == 200
    response = _check(anon, "R-" + "1" * 18, "K" * 80)  # 20 and 80 characters
    assert response.status_code == 200
    assert NOT_FOUND in response.text
