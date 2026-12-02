"""Fetch a URL and return its title, description and favicon."""

import logging
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from preview_app.services.public_host import check_public_url
from preview_app.utils.constants import (
    HEADERS,
    MAX_CONTENT_BYTES,
    MAX_REDIRECTS,
    REQUEST_TIMEOUT,
    PreviewData,
)
from preview_app.utils.errors import FetchFailed, NotHTML

logger = logging.getLogger(__name__)


def _fetch_html(url: str) -> tuple[bytes, str | None, str]:
    """The page's bytes, its charset and final URL; every redirect hop is checked."""
    current = url
    # Redirects are followed here, not by requests, so each hop passes the SSRF check.
    for _ in range(MAX_REDIRECTS + 1):
        check_public_url(current)
        with requests.get(
            current,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            stream=True,
            allow_redirects=False,
        ) as response:
            if response.is_redirect:
                current = urljoin(current, response.headers["Location"])
                continue
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                raise NotHTML()
            content = response.raw.read(MAX_CONTENT_BYTES, decode_content=True)
            charset = response.encoding if "charset" in content_type.lower() else None
            return content, charset, current
    raise FetchFailed()


def fetch_preview(url: str) -> PreviewData:
    """Private host → 400; not HTML → 415; network, HTTP error or loop → 502."""
    try:
        content, charset, final_url = _fetch_html(url)
    except requests.RequestException:
        logger.warning("Failed to fetch preview for %s", url, exc_info=True)
        raise FetchFailed() from None

    soup = BeautifulSoup(content, "html.parser", from_encoding=charset)
    return PreviewData(
        title=extract_title(soup),
        description=extract_description(soup),
        favicon=extract_favicon(soup, final_url),
    )
