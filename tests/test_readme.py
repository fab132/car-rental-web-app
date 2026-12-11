"""The README's images and file links point at files that exist, and every
screenshot in docs/screenshots/ is shown in the README."""

import re
from urllib.parse import unquote

from app.settings import PROJECT_ROOT

README = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
SCREENSHOTS = PROJECT_ROOT / "docs" / "screenshots"


def _local_targets() -> set[str]:
    markdown = re.findall(r"\]\(([^)#\s]+)", README)
    html = re.findall(r'<img src="([^"]+)"', README)
    return {unquote(t) for t in markdown + html if "://" not in t and not t.startswith("mailto:")}


def test_every_local_link_and_image_in_the_readme_exists():
    missing = sorted(t for t in _local_targets() if not (PROJECT_ROOT / t).exists())
    assert missing == []


def test_every_screenshot_is_shown_in_the_readme():
    files = sorted(p.name for p in SCREENSHOTS.glob("*.jpg"))
    assert files, "no screenshots in docs/screenshots/"
    unused = [name for name in files if f"docs/screenshots/{name}" not in README]
    assert unused == []


def test_screenshots_have_alt_text():
    for tag in re.findall(r'<img src="docs/screenshots/[^>]+>', README):
        assert re.search(r'alt="[^"]{10,}"', tag), tag
