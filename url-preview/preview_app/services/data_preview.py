"""Fetch a URL and return its title, description and favicon."""

import logging

import requests
from bs4 import BeautifulSoup

from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from preview_app.utils.constants import (
    HEADERS,
    MAX_CONTENT_BYTES,
    REQUEST_TIMEOUT,
    PreviewData,
)
from preview_app.utils.errors import FetchFailed, NotHTML

logger = logging.getLogger(__name__)


def fetch_preview(url: str) -> PreviewData:
    """Not HTML → ``NotHTML`` (415); network or HTTP error → ``FetchFailed`` (502)."""
    try:
        with requests.get(
            url, headers=HEADERS, timeout=REQUEST_TIMEOUT, stream=True
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                raise NotHTML()
            content = response.raw.read(MAX_CONTENT_BYTES, decode_content=True)
            charset = response.encoding if "charset" in content_type.lower() else None
            final_url = response.url
    except requests.RequestException:
        logger.warning("Failed to fetch preview for %s", url, exc_info=True)
        raise FetchFailed() from None

    soup = BeautifulSoup(content, "html.parser", from_encoding=charset)
    return PreviewData(
        title=extract_title(soup),
        description=extract_description(soup),
        favicon=extract_favicon(soup, final_url),
    )
