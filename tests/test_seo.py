"""Search engine optimisation of the public pages, focused on the login page.

The login page is the public entry point for staff, so search engines may index
it with a clear title, description, keywords, canonical address and preview
card. Staff screens stay out of the index (tests/test_views.py), and
robots.txt and sitemap.xml point crawlers at the public pages only.
"""

import json
import re

import pytest

from app.settings import PROJECT_ROOT

BASE = "http://testserver"


def _json_ld(page: str) -> dict:
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    assert match, "no JSON-LD block"
    return json.loads(match.group(1))


# ---- login page ----

def test_login_page_title_names_the_brand_and_the_purpose(anon):
    page = anon.get("/login").text
    assert "<title>Staff sign in — CityCar Rental</title>" in page
    assert "<h1>CityCar Rental staff sign in</h1>" in page


def test_login_page_has_description_and_keywords(anon):
    page = anon.get("/login").text
    assert '<meta name="description" content="Sign in to CityCar Rental' in page
    keywords = re.search(r'<meta name="keywords" content="([^"]+)">', page).group(1)
    for word in ("CityCar Rental", "car rental", "staff login", "passkey"):
        assert word in keywords


def test_login_page_may_be_indexed(anon):
    page = anon.get("/login").text
    assert '<meta name="robots" content="index, follow">' in page
    assert "noindex" not in page


def test_login_canonical_url_drops_the_next_parameter(anon):
    page = anon.get("/login?next=/queue").text
    assert f'<link rel="canonical" href="{BASE}/login">' in page


def test_login_canonical_url_uses_the_public_url(anon, monkeypatch):
    from app import templating
    monkeypatch.setattr(templating, "_public_url", lambda: "https://citycar.example")
    page = anon.get("/login").text
    assert '<link rel="canonical" href="https://citycar.example/login">' in page
    assert '<meta property="og:url" content="https://citycar.example/login">' in page


def test_login_page_has_a_social_preview_card(anon):
    page = anon.get("/login").text
    assert '<meta property="og:type" content="website">' in page
    assert '<meta property="og:site_name" content="CityCar Rental">' in page
    assert '<meta property="og:title" content="Staff sign in — CityCar Rental">' in page
    assert f'<meta property="og:image" content="{BASE}/static/img/logo.png">' in page
    assert '<meta property="og:image:width" content="512">' in page
    assert '<meta property="og:image:height" content="512">' in page
    assert '<meta property="og:image:alt" content="CityCar Rental logo">' in page
    assert '<meta name="twitter:card" content="summary">' in page


def test_login_page_has_structured_data(anon):
    data = _json_ld(anon.get("/login").text)
    assert data["@type"] == "WebPage"
    assert data["url"] == f"{BASE}/login"
    assert data["publisher"]["name"] == "CityCar Rental"
    assert data["publisher"]["logo"] == f"{BASE}/static/img/logo.png"


def test_login_page_shows_the_logo_with_alt_text(anon):
    page = anon.get("/login").text
    assert '<img src="/static/img/logo.svg" alt="CityCar Rental logo"' in page


@pytest.mark.parametrize("path", ["/", "/login", "/status"])
def test_every_page_has_a_favicon(anon, path):
    assert '<link rel="icon" href="/static/img/logo.svg" type="image/svg+xml">' in anon.get(path).text


# ---- crawler files ----

def test_robots_txt_allows_public_pages_and_blocks_staff_screens(anon):
    response = anon.get("/robots.txt")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    for path in ("/$", "/login$", "/status$"):
        assert f"Allow: {path}" in body
    for path in ("/overview", "/queue", "/new-rental", "/status/", "/docs"):
        assert f"Disallow: {path}" in body
    assert f"Sitemap: {BASE}/sitemap.xml" in body


def test_sitemap_lists_only_public_pages(anon):
    response = anon.get("/sitemap.xml")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    locations = re.findall(r"<loc>([^<]+)</loc>", response.text)
    assert locations == [f"{BASE}/", f"{BASE}/login", f"{BASE}/status"]


# ---- logo ----

def test_logo_is_served_as_svg(anon):
    response = anon.get("/static/img/logo.svg")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert ">CityCar Rental</title>" in response.text


def test_logo_png_is_a_512_pixel_square():
    # Social networks and schema.org logos need a bitmap; many ignore SVG.
    path = PROJECT_ROOT / "app" / "static" / "img" / "logo.png"
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    assert (width, height) == (512, 512)


def test_logo_png_is_served(anon):
    response = anon.get("/static/img/logo.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_apple_touch_icon_uses_the_png(anon):
    assert '<link rel="apple-touch-icon" href="/static/img/logo.png">' in anon.get("/login").text


def test_readme_shows_the_logo():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert '<img src="app/static/img/logo.svg"' in readme.splitlines()[0] + readme.splitlines()[1]


# ---- one logo everywhere ----

@pytest.mark.parametrize("path", ["/", "/login", "/status"])
def test_top_bar_shows_the_logo_instead_of_the_text_badge(anon, path):
    page = anon.get(path).text
    # Decorative next to the brand name, so empty alt text (WCAG 1.1.1).
    assert '<img src="/static/img/logo.svg" alt="" class="cc-logo-img" width="34" height="34">' in page
    assert '<span class="mark">CC</span>' not in page


def test_login_panel_is_centred(anon):
    assert '<div class="cc-panel cc-narrow cc-centred">' in anon.get("/login").text


def test_centred_panel_style_exists():
    css = (PROJECT_ROOT / "app" / "static" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".cc-centred{margin-left:auto; margin-right:auto;}" in css
