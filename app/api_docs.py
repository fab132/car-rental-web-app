"""Shared pieces of the API contract, so every router documents responses alike.

RecordId: a path id that must be at least 1.
error(): a documented error with the ErrorOut body ({"detail": "..."}).
created(): a 201 answer that carries a Location header with the new resource's path.
"""

from typing import Annotated, Any

from fastapi import Path

from app.models import ErrorOut

# Database ids start at 1; 0 or a negative id is invalid input (422), not "not found".
RecordId = Annotated[int, Path(ge=1, description="Database id, starting at 1")]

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
