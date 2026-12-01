"""The API contract: the committed OpenAPI file (docs/openapi.json) must
describe the implemented API, created resources say where they live, every
operation has a stable name, and errors have one documented shape.

After an intended API change, regenerate the file with
    python scripts/export_openapi.py
and commit it together with the change."""

import json
import re
from pathlib import Path

import pytest

from app.main import app
from app.settings import PROJECT_ROOT

CONTRACT_FILE = PROJECT_ROOT / "docs" / "openapi.json"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

EXPECTED_OPERATIONS = {
    "issueToken", "readCurrentUser", "checkHealth",
    "listCars", "listAvailableCars", "readCar", "createCar", "replaceCar", "deleteCar",
    "listCustomers", "readCustomer", "createCustomer", "replaceCustomer", "deleteCustomer",
    "listRentals", "readRental", "createRental", "replaceRental", "deleteRental",
    "cancelRental",
}

NEW_CAR = {"make": "Fiat", "model": "500", "plate": "AG 999 999",
           "category": "compact", "parking_spot": "C1"}
NEW_CUSTOMER = {"name": "Lea Brunner", "licence_number": "CH 3141592"}


def _operations(schema: dict):
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            if method in HTTP_METHODS:
                yield path, method, operation


def _summary(schema: dict) -> dict:
    """What the contract promises, without formatting details that differ
    between FastAPI versions: operations, parameters, request bodies,
    response codes and the fields of every model."""
    operations = {
        f"{method.upper()} {path}": {
            "operationId": op.get("operationId"),
            "parameters": sorted((p["in"], p["name"], p.get("required", False))
                                 for p in op.get("parameters", [])),
            "requestBody": json.dumps(op.get("requestBody", {}).get("content", {}), sort_keys=True),
            "responses": sorted(op["responses"]),
            "security": bool(op.get("security")),
        }
        for path, method, op in _operations(schema)
    }
    models = {
        name: {"properties": sorted(model.get("properties", {})),
               "required": sorted(model.get("required", []))}
        for name, model in schema["components"]["schemas"].items()
    }
    return {"operations": operations, "models": models}


# ---------- 10. committed contract = implemented API ----------

def test_committed_contract_matches_the_implemented_api():
    committed = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    assert _summary(app.openapi()) == _summary(committed), (
        "docs/openapi.json is out of date: run python scripts/export_openapi.py")


# ---------- 9. stable operation names ----------

def test_every_operation_has_a_chosen_operation_id():
    ids = [op.get("operationId") for _, _, op in _operations(app.openapi())]
    assert set(ids) == EXPECTED_OPERATIONS
    assert len(ids) == len(set(ids))


# ---------- 11. one documented error shape ----------

def test_every_documented_error_has_the_error_schema():
    for path, method, op in _operations(app.openapi()):
        for code, response in op["responses"].items():
            if code in {"401", "403", "404", "409", "429"}:
                schema = response["content"]["application/json"]["schema"]
                assert schema["$ref"].endswith("/ErrorOut"), f"{method} {path} {code}"


NO_PERMISSION_NEEDED = {"readCurrentUser"}  # any signed-in staff member, so never 403


def test_protected_operations_document_401_and_403():
    for path, method, op in _operations(app.openapi()):
        if op.get("security"):
            assert "401" in op["responses"], f"{method} {path}"
            if op["operationId"] not in NO_PERMISSION_NEEDED:
                assert "403" in op["responses"], f"{method} {path}"


@pytest.mark.parametrize("method, path, expected", [
    ("get", "/cars/999", 404),
    ("delete", "/cars/1", 409),
])
def test_error_bodies_match_the_error_schema(client, method, path, expected):
    response = client.request(method, path)
    assert response.status_code == expected
    assert set(response.json()) == {"detail"}
    assert isinstance(response.json()["detail"], str)


def test_reversed_dates_give_the_standard_validation_error(client):
    response = client.get("/cars/available", params={"pickup_date": "2026-09-27",
                                                     "return_date": "2026-09-24"})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail[0]["loc"] == ["query", "return_date"]
    assert "after pickup_date" in detail[0]["msg"]


# ---------- 8. Location header on 201 Created ----------

@pytest.mark.parametrize("path, body, key", [
    ("/cars", NEW_CAR, "car_id"),
    ("/customers", NEW_CUSTOMER, "customer_id"),
])
def test_created_resource_says_where_it_lives(client, path, body, key):
    response = client.post(path, json=body)
    assert response.status_code == 201
    location = response.headers["location"]
    assert location == f"{path}/{response.json()[key]}"
    assert client.get(location).json() == response.json()


def test_created_rental_says_where_it_lives(client, rental_body):
    response = client.post("/rentals", json=rental_body)
    assert response.headers["location"] == "/rentals/R-106"
    assert client.get(response.headers["location"]).json() == response.json()


def test_create_operations_document_the_location_header():
    for path, method, op in _operations(app.openapi()):
        if method == "post" and "201" in op["responses"]:
            assert "Location" in op["responses"]["201"].get("headers", {}), path


# ---------- 12. exact tested versions ----------

def _names(lines) -> set[str]:
    names = set()
    for line in lines:
        line = line.split("#")[0].strip()
        if line:
            names.add(re.split(r"[\[<>=!~ ]", line, maxsplit=1)[0].lower().replace("_", "-"))
    return names


def test_lock_file_pins_every_dependency_to_one_version():
    lock = (PROJECT_ROOT / "requirements-lock.txt").read_text(encoding="utf-8").splitlines()
    pinned = [line for line in lock if line.strip() and not line.startswith("#")]
    assert all("==" in line for line in pinned)
    wanted = _names(Path(PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines())
    assert wanted <= _names(pinned)
