"""Fetch a URL and return its title, description and favicon."""

import logging

import requests
from bs4 import BeautifulSoup

from preview_app.exceptions import FetchFailed
from preview_app.services.fetch_html import fetch_html
from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from short_url_preview.network.circuit_breaker import call_for_domain

logger = logging.getLogger(__name__)


def fetch_preview(url: str) -> dict[str, str]:
    """Private host → 400; not HTML → 415; failed fetch → 502; failing domain → 503."""
    try:
        content, charset, final_url = call_for_domain(url, fetch_html, url)
    except requests.RequestException:
        logger.warning("Failed to fetch preview for %s", url, exc_info=True)
        raise FetchFailed() from None

    soup = BeautifulSoup(content, "html.parser", from_encoding=charset)
    return {
        "title": extract_title(soup),
        "description": extract_description(soup),
        "favicon": extract_favicon(soup, final_url),
    }
