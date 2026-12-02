"""Fetch a URL and return its title, description and favicon."""

import logging
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from django.conf import settings
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from preview_app.exceptions import FetchFailed, NotHTML, is_transient
from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from preview_app.utils.constants import HEADERS, MAX_CONTENT_BYTES, MAX_REDIRECTS
from preview_app.validations.url import check_public_url
from short_url_preview.network.circuit_breaker import call_for_domain

logger = logging.getLogger(__name__)


@retry(
    retry=retry_if_exception(is_transient),
    stop=stop_after_attempt(settings.FETCH_ATTEMPTS),
    wait=wait_exponential(multiplier=settings.FETCH_BACKOFF),
    reraise=True,
)
def _fetch_html(url: str) -> tuple[bytes, str | None, str]:
    """The page's bytes, its charset and final URL; every redirect hop is checked."""
    current = url
    # Redirects are followed here, not by requests, so each hop passes the SSRF check.
    for _ in range(MAX_REDIRECTS + 1):
        check_public_url(current)
        with requests.get(
            current,
            headers=HEADERS,
            timeout=settings.FETCH_TIMEOUT,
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


def fetch_preview(url: str) -> dict[str, str]:
    """Private host → 400; not HTML → 415; failed fetch → 502; failing domain → 503."""
    try:
        content, charset, final_url = call_for_domain(url, _fetch_html, url)
    except requests.RequestException:
        logger.warning("Failed to fetch preview for %s", url, exc_info=True)
        raise FetchFailed() from None

    soup = BeautifulSoup(content, "html.parser", from_encoding=charset)
    return {
        "title": extract_title(soup),
        "description": extract_description(soup),
        "favicon": extract_favicon(soup, final_url),
    }
