"""Read the title, description and favicon from parsed HTML."""

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from preview_app.utils.constants import ICON_RELS


def _meta_content(soup: BeautifulSoup, attr: str, value: str) -> str | None:
    """The stripped ``content`` of the first ``<meta attr="value">``, if any."""
    tag = soup.find("meta", attrs={attr: value})
    content = tag.get("content") if tag else None
    if not isinstance(content, str):
        return None
    return content.strip() or None


def extract_title(soup: BeautifulSoup) -> str:
    """``og:title`` first, else ``<title>``, else empty."""
    og_title = _meta_content(soup, "property", "og:title")
    if og_title:
        return og_title
    return soup.title.get_text(strip=True) if soup.title else ""


def extract_description(soup: BeautifulSoup) -> str:
    """``<meta name="description">`` first, else ``og:description``, else empty."""
    return (
        _meta_content(soup, "name", "description")
        or _meta_content(soup, "property", "og:description")
        or ""
    )


def extract_favicon(soup: BeautifulSoup, base_url: str) -> str:
    """The first icon ``<link>`` as an absolute URL, else ``/favicon.ico``."""
    for link in soup.find_all("link", href=True):
        rels = {rel.lower() for rel in link.get_attribute_list("rel") if rel}
        href = link.get("href")
        if rels & ICON_RELS and isinstance(href, str):
            return urljoin(base_url, href)
    return urljoin(base_url, "/favicon.ico")
