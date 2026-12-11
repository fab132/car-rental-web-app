"""robots.txt and sitemap.xml for search engines (lecture 09, SEO).

Only the public pages are listed and allowed: the home page, the staff login
page and the customer status form. Staff screens and the personal status
result pages (/status/R-...) are disallowed; they also carry noindex.
"""

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, Response

from app.templating import absolute_url

router = APIRouter(include_in_schema=False)

PUBLIC_PAGES = ("/", "/login", "/status")
PRIVATE_PREFIXES = ("/overview", "/queue", "/new-rental", "/status/",
                    "/auth/", "/docs", "/redoc", "/openapi.json",
                    "/cars", "/customers", "/rentals")


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt(request: Request) -> str:
    lines = ["User-agent: *"]
    lines += [f"Allow: {path}$" for path in PUBLIC_PAGES]
    lines += [f"Disallow: {prefix}" for prefix in PRIVATE_PREFIXES]
    lines += ["", f"Sitemap: {absolute_url(request, '/sitemap.xml')}", ""]
    return "\n".join(lines)


@router.get("/sitemap.xml")
def sitemap_xml(request: Request) -> Response:
    urls = "".join(f"  <url><loc>{absolute_url(request, path)}</loc></url>\n"
                   for path in PUBLIC_PAGES)
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{urls}</urlset>\n")
    return Response(body, media_type="application/xml")
