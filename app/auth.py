"""Access checks as FastAPI dependencies, shared by API routes and pages.

    identity (token)  ->  account and role (database)  ->  permission  ->  service

A denied request raises before the route body runs, so the service is never
called and nothing is stored.

- API routes:  require_api("admin:write")   -> 401 without a valid Bearer token, 403 without the permission.
- Pages:       require_page("rentals:prepare") -> to /login without a valid cookie, 403 page without the permission.
- Page forms:  require_form("rentals:prepare") -> as require_page, plus a matching CSRF token.
"""

from collections.abc import Callable

from fastapi import Depends, Form, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer

from app.accounts import AccountService
from app.dependencies import get_account_service
from app.security import (COOKIE_NAME, InvalidToken, Principal, csrf_matches,
                          csrf_token_for, decode_access_token)

bearer_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

CSRF_MESSAGE = ("This form has expired or was not sent from a CityCar page. "
                "Reload the page and try again.")


class LoginRequired(Exception):
    """A page needs a signed-in staff member; main.py redirects to /login."""

    def __init__(self, next_path: str):
        super().__init__(next_path)
        self.next_path = next_path


class PageForbidden(Exception):
    """Signed in, but not allowed; main.py renders the 403 page."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def safe_next(path: str | None) -> str:
    """Only redirect to a path on this site after sign-in, never to another host."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path


def _resolve(token: str | None, accounts: AccountService) -> tuple[Principal, dict] | None:
    if not token:
        return None
    try:
        claims = decode_access_token(token)
    except InvalidToken:
        return None
    principal = accounts.principal(claims["sub"])
    return (principal, claims) if principal else None


# ---------- API ----------

def require_api(permission: str) -> Callable[..., Principal]:
    def dependency(token: str | None = Depends(bearer_scheme),
                   accounts: AccountService = Depends(get_account_service)) -> Principal:
        resolved = _resolve(token, accounts)
        if resolved is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in or token expired",
                                headers={"WWW-Authenticate": "Bearer"})
        principal, _ = resolved
        if not principal.can(permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing permission {permission}")
        return principal
    return dependency


AUTH_RESPONSES = {
    401: {"description": "Missing, invalid or expired Bearer token"},
    403: {"description": "Signed in, but the role lacks the permission"},
}


# ---------- pages ----------

def optional_page_user(request: Request,
                       accounts: AccountService = Depends(get_account_service)) -> Principal | None:
    """The signed-in staff member, or None for a visitor. Stored for the templates."""
    resolved = _resolve(request.cookies.get(COOKIE_NAME), accounts)
    if resolved is None:
        return None
    principal, claims = resolved
    request.state.user = principal
    request.state.claims = claims
    request.state.csrf = csrf_token_for(claims)
    return principal


def require_page(permission: str | None) -> Callable[..., Principal]:
    """permission=None: any signed-in staff member."""
    def dependency(request: Request,
                   user: Principal | None = Depends(optional_page_user)) -> Principal:
        if user is None:
            raise LoginRequired(request.url.path)
        if permission and not user.can(permission):
            raise PageForbidden("Your role is not allowed to use this screen.")
        return user
    return dependency


def require_form(permission: str | None) -> Callable[..., Principal]:
    """For POST forms: the page permission and the CSRF token from the form."""
    def dependency(request: Request,
                   user: Principal = Depends(require_page(permission)),
                   csrf: str | None = Form(None)) -> Principal:
        if not csrf_matches(request.state.claims, csrf):
            raise PageForbidden(CSRF_MESSAGE)
        return user
    return dependency
