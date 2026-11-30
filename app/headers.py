"""Security headers on every response (as in Station Bar, lecture 08).

- The pages load no scripts at all, so the policy forbids scripts. Styles and
  fonts may come only from this site, Bootstrap's CDN and Google Fonts.
- No page may be shown inside a frame on another site (clickjacking).
- Responses are not cached, so a shared or back-buttoned browser does not show
  a staff page or a token after sign-out. Static CSS may be cached.
- Swagger UI (/docs) needs its own scripts, so it gets only the frame rule.
- Over HTTPS (Railway), browsers are told to keep using HTTPS (HSTS).
"""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from app.settings import get_auth_settings

DOCS_PATHS = ("/docs", "/redoc", "/docs/oauth2-redirect")
STATIC_PREFIX = "/static/"
HSTS_SECONDS = 31536000  # one year

PAGE_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'none'",
    "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "base-uri 'none'",
    "object-src 'none'",
])
DOCS_POLICY = "frame-ancestors 'none'"


def security_headers(path: str, https: bool) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": DOCS_POLICY if path in DOCS_PATHS else PAGE_POLICY,
    }
    if not path.startswith(STATIC_PREFIX):
        headers["Cache-Control"] = "no-store"
        headers["Pragma"] = "no-cache"
    if https:
        headers["Strict-Transport-Security"] = f"max-age={HSTS_SECONDS}"
    return headers


async def add_security_headers(request: Request,
                               call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    response = await call_next(request)
    response.headers.update(security_headers(request.url.path, get_auth_settings().cookie_secure))
    return response
