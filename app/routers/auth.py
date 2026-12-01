"""Sign-in and sign-out.

Two ways in, one result: the app's own signed token (app/security.py).

- Passkey through Pocket ID:  GET /login/passkey -> Pocket ID -> GET /auth/callback
- Password (fallback, and for the API):  POST /login (pages), POST /auth/token (API)

Pages get the token as an HttpOnly cookie; the API returns it as JSON for the
"Authorization: Bearer" header (the Authorize button in /docs uses this).
"""

import logging

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from app import oidc
from app.accounts import AccountService
from app.api_docs import error
from app.auth import optional_page_user, require_api, require_form, safe_next
from app.dependencies import get_account_service
from app.rate_limit import TOO_MANY_ATTEMPTS, WINDOW_SECONDS, LoginLimiter
from app.security import COOKIE_NAME, Principal, create_access_token
from app.settings import get_auth_settings
from app.templating import render

logger = logging.getLogger(__name__)

pages = APIRouter(tags=["auth"], include_in_schema=False)
api = APIRouter(tags=["auth"])

NEXT_KEY = "citycar_next"
WRONG_CREDENTIALS = "Wrong username or password."
MISSING_CREDENTIALS = "Enter your username and password."
NO_ACCOUNT = ("Your passkey worked, but there is no CityCar staff account for this "
              "identity. Ask an administrator to add you.")
PASSKEY_FAILED = "Passkey sign-in did not complete. Try again or use your password."


def get_login_limiter(request: Request) -> LoginLimiter:
    return request.app.state.login_limiter


def _check_password(accounts: AccountService, limiter: LoginLimiter,
                    username: str, password: str) -> Principal | None:
    """Password sign-in with the failed-login limit; the caller checks blocked() first."""
    principal = accounts.authenticate(username, password)
    if principal is None:
        limiter.record_failure(username)
        logger.info("Password sign-in failed")  # no username or password in the log
    else:
        limiter.record_success(username)
    return principal


class MeOut(BaseModel):
    """Who the Bearer token belongs to and what the role may do. Read from the
    database on every request, so a changed role shows at once."""

    username: str = Field(examples=["marco"])
    role: str = Field(examples=["desk"])
    permissions: list[str] = Field(examples=[["customers:read", "rentals:cancel",
                                              "rentals:create", "rentals:handover",
                                              "rentals:read"]])


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


def _signed_in(principal: Principal, next_path: str | None) -> RedirectResponse:
    settings = get_auth_settings()
    response = RedirectResponse(safe_next(next_path), status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        COOKIE_NAME,
        create_access_token(principal.username),
        max_age=settings.token_minutes * 60,
        httponly=True,  # not readable by page scripts
        secure=settings.cookie_secure,  # HTTPS only on Railway
        samesite="lax",  # not sent with form posts from other sites
        path="/",
    )
    logger.info("Signed in: %s (%s)", principal.username, principal.role)
    return response


def _login_page(request: Request, status_code: int = 200, **context) -> object:
    return render(request, "login.html", {
        "passkey_enabled": oidc.get_client() is not None,
        "next": safe_next(context.pop("next", None)),
        **context,
    }, status_code=status_code)


# ---------- pages ----------

@pages.get("/login")
def login_form(request: Request, next: str = "/",
               user: Principal | None = Depends(optional_page_user)):
    if user:
        return RedirectResponse(safe_next(next), status_code=status.HTTP_303_SEE_OTHER)
    return _login_page(request, next=next)


@pages.post("/login")
def login_with_password(request: Request,
                        username: str = Form("", max_length=50),
                        password: str = Form("", max_length=200),
                        next: str = Form("/"),
                        accounts: AccountService = Depends(get_account_service),
                        limiter: LoginLimiter = Depends(get_login_limiter)):
    if not username.strip() or not password:
        return _login_page(request, status.HTTP_400_BAD_REQUEST, next=next,
                           error=MISSING_CREDENTIALS, username=username)
    if limiter.blocked(username):
        return _login_page(request, status.HTTP_429_TOO_MANY_REQUESTS, next=next,
                           error=TOO_MANY_ATTEMPTS, username=username)
    principal = _check_password(accounts, limiter, username.strip(), password)
    if principal is None:
        return _login_page(request, status.HTTP_401_UNAUTHORIZED, next=next,
                           error=WRONG_CREDENTIALS, username=username)
    return _signed_in(principal, next)


@pages.get("/login/passkey")
async def login_with_passkey(request: Request, next: str = "/"):
    client = oidc.get_client()
    if client is None:
        return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
    request.session[NEXT_KEY] = safe_next(next)
    public_url = get_auth_settings().public_url
    callback = f"{public_url}/auth/callback" if public_url else str(request.url_for("oidc_callback"))
    return await client.authorize_redirect(request, callback)


@pages.get("/auth/callback", name="oidc_callback")
async def oidc_callback(request: Request,
                        accounts: AccountService = Depends(get_account_service)):
    client = oidc.get_client()
    if client is None:
        return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
    try:
        token = await client.authorize_access_token(request)
    except OAuthError as exc:
        logger.warning("Pocket ID sign-in failed: %s", exc.error)
        return _login_page(request, status.HTTP_400_BAD_REQUEST, error=PASSKEY_FAILED)
    claims = token.get("userinfo") or {}
    principal = await run_in_threadpool(accounts.principal_for_identity, claims)
    if principal is None:
        logger.info("Pocket ID identity without local account: sub=%s", claims.get("sub"))
        return render(request, "forbidden.html", {"message": NO_ACCOUNT},
                      status_code=status.HTTP_403_FORBIDDEN)
    return _signed_in(principal, request.session.pop(NEXT_KEY, "/"))


@pages.post("/logout")
def logout(user: Principal = Depends(require_form(None))):
    response = RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(COOKIE_NAME, path="/")
    logger.info("Signed out: %s", user.username)
    return response


# ---------- API ----------

@api.post("/auth/token", operation_id="issueToken", response_model=TokenOut,
          responses={401: error("Wrong username or password"),
                     429: error("Too many failed attempts for this username; retry after 60 s")})
def issue_token(form: OAuth2PasswordRequestForm = Depends(),
                accounts: AccountService = Depends(get_account_service),
                limiter: LoginLimiter = Depends(get_login_limiter)):
    """Exchange a staff username and password for a Bearer token for the API.
    Passkey-only accounts sign in on the pages instead. The answer is never
    cached (Cache-Control: no-store)."""
    if limiter.blocked(form.username):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY_ATTEMPTS,
                            headers={"Retry-After": str(WINDOW_SECONDS)})
    principal = _check_password(accounts, limiter, form.username.strip(), form.password)
    if principal is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, WRONG_CREDENTIALS,
                            headers={"WWW-Authenticate": "Bearer"})
    minutes = get_auth_settings().token_minutes
    return TokenOut(access_token=create_access_token(principal.username),
                    expires_in=minutes * 60)


@api.get("/auth/me", operation_id="readCurrentUser", response_model=MeOut,
         responses={401: error("Missing, invalid or expired Bearer token")})
def read_current_user(user: Principal = Depends(require_api(None))):
    """The signed-in staff member's username, role and permissions. Useful to
    check which token is active before trying a protected operation."""
    return MeOut(username=user.username, role=user.role, permissions=sorted(user.permissions))
