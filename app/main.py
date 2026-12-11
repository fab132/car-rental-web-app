"""Application entry point.

Run locally (reads the settings from .env, see .env.example):
    uvicorn app.main:app --reload --env-file .env
Interactive docs: http://localhost:8000/docs (Authorize with a staff account)
"""

from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.auth import LoginRequired, PageForbidden
from app.errors import ConflictError, NotFoundError
from app.headers import add_security_headers
from app.rate_limit import LoginLimiter, status_limiter
from app.routers import auth, cars, customers, rentals, seo, views
from app.settings import STATIC_DIR, get_auth_settings
from app.templating import render

OIDC_STATE_SECONDS = 600  # time allowed to finish a passkey sign-in at Pocket ID

settings = get_auth_settings()  # fails fast if CARRENTAL_SECRET_KEY is missing

app = FastAPI(
    title="CityCar Rental API",
    version="0.2.0",
    description="CRUD for cars, customers and rentals. Every route except /health "
                "needs a Bearer token from POST /auth/token; the role decides which "
                "operations are allowed. The workflow screens (/, /overview, /queue, "
                "/new-rental, /status) use the same services and are not part of this "
                "contract.",
)

# Holds only the OIDC state, nonce and PKCE verifier during a passkey sign-in.
# Signed with the secret key; the staff session itself is the token cookie.
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="citycar_oidc",
    max_age=OIDC_STATE_SECONDS,
    same_site="lax",
    https_only=settings.cookie_secure,
)

app.middleware("http")(add_security_headers)
app.state.login_limiter = LoginLimiter()
app.state.status_limiter = status_limiter()

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.exception_handler(NotFoundError)
def not_found(_: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ConflictError)
def conflict(_: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(LoginRequired)
def login_required(_: Request, exc: LoginRequired) -> RedirectResponse:
    return RedirectResponse(f"/login?next={quote(exc.next_path)}", status_code=303)


@app.exception_handler(PageForbidden)
def page_forbidden(request: Request, exc: PageForbidden):
    return render(request, "forbidden.html", {"message": exc.message}, status_code=403)


app.include_router(views.router)
app.include_router(seo.router)
app.include_router(auth.pages)
app.include_router(auth.api)
app.include_router(cars.router)
app.include_router(customers.router)
app.include_router(rentals.router)


@app.get("/health", tags=["meta"], operation_id="checkHealth")
def health() -> dict[str, str]:
    return {"status": "ok"}
