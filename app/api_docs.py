"""Shared pieces of the API contract, so every router documents responses alike.

error(): a documented error with the ErrorOut body ({"detail": "..."}).
created(): a 201 answer that carries a Location header with the new resource's path.
"""

from typing import Any

from app.models import ErrorOut

LOCATION_HEADER = {
    "Location": {"description": "Path of the created resource", "schema": {"type": "string"}},
}


def error(description: str) -> dict[str, Any]:
    return {"model": ErrorOut, "description": description}


def created(description: str) -> dict[str, Any]:
    return {"description": description, "headers": LOCATION_HEADER}


AUTH_RESPONSES = {
    401: error("Missing, invalid or expired Bearer token"),
    403: error("Signed in, but the role lacks the permission"),
}
