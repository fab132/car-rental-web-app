"""Shared Jinja2 setup for every HTML route.

render() adds the signed-in staff member and their form CSRF token, which the
auth dependencies store on request.state, so every template can show the
right navigation and put the token in its forms.
"""

from datetime import date

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.settings import TEMPLATES_DIR

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _fmt_date(value) -> str:
    if isinstance(value, str):
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    return value.strftime("%d.%m.%Y")


templates.env.filters["fmtdate"] = _fmt_date


def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {
        "user": getattr(request.state, "user", None),
        "csrf": getattr(request.state, "csrf", None),
        **context,
    }, status_code=status_code)
