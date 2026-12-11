"""Shared Jinja2 setup for every HTML route.

render() adds the signed-in staff member and their form CSRF token, which the
auth dependencies store on request.state, so every template can show the
right navigation and put the token in its forms.
"""

from datetime import date

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.settings import TEMPLATES_DIR, get_auth_settings

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _fmt_date(value) -> str:
    if isinstance(value, str):
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    return value.strftime("%d.%m.%Y")


templates.env.filters["fmtdate"] = _fmt_date


def _public_url() -> str | None:
    return get_auth_settings().public_url


def absolute_url(request: Request, path: str) -> str:
    """Full address of a page for search engines (canonical link, sitemap, preview card).

    Uses CARRENTAL_PUBLIC_URL when set, because behind Railway's proxy the
    request may look like plain http; otherwise the address of this request.
    Query strings such as ?next= are never part of it.
    """
    base = _public_url() or str(request.base_url).rstrip("/")
    return f"{base}{path}"


templates.env.globals["absolute_url"] = absolute_url


def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {
        "user": getattr(request.state, "user", None),
        "csrf": getattr(request.state, "csrf", None),
        **context,
    }, status_code=status_code)
