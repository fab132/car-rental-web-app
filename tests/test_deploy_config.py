"""Railway builds the app with Railpack. Railpack only guesses a FastAPI start
command when main.py is in the project root; ours is app/main.py, so the repo
must name the start command in railpack.json (Railway's own railway.json is
no longer read for this; a deployment on 30.11 failed with "No start command
detected")."""

import json

from app.settings import PROJECT_ROOT


def _railpack() -> dict:
    return json.loads((PROJECT_ROOT / "railpack.json").read_text(encoding="utf-8"))


def test_railpack_config_names_the_start_command():
    command = _railpack()["deploy"]["startCommand"]
    assert "uvicorn app.main:app" in command
    assert "--host 0.0.0.0" in command
    assert "${PORT:-8000}" in command  # Railway sets PORT; 8000 elsewhere


def test_python_version_is_pinned_for_the_build():
    assert (PROJECT_ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.13"


def test_deprecated_railway_config_is_gone():
    assert not (PROJECT_ROOT / "railway.json").exists()
