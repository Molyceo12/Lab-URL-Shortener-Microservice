"""Fetch a URL and return its title, description and favicon."""

import logging
from functools import lru_cache
from urllib.parse import urlparse

import pybreaker
import requests
from bs4 import BeautifulSoup

from preview_app.exceptions import DomainUnavailable, FetchFailed, is_transient
from preview_app.services.fetch_html import fetch_html
from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from short_url_preview.network.circuit_breaker import SharedBreaker

logger = logging.getLogger(__name__)

FAIL_MAX = 3
COOLDOWN = 60


@lru_cache(maxsize=1024)
def domain_breaker(host: str) -> SharedBreaker:
    """One breaker per target domain; only transient failures count."""
    return SharedBreaker(
        f"preview:{host}",
        fail_max=FAIL_MAX,
        cooldown=COOLDOWN,
        ignore=lambda exc: not is_transient(exc),
    )


def fetch_preview(url: str) -> dict[str, str]:
    """Private host → 400; not HTML → 415; failed fetch → 502; failing domain → 503."""
    circuit = domain_breaker(urlparse(url).hostname or "")
    try:
        content, charset, final_url = circuit.call(fetch_html, url)
    except pybreaker.CircuitBreakerError:
        raise DomainUnavailable() from None
    except requests.RequestException:
        logger.warning("Failed to fetch preview for %s", url, exc_info=True)
        raise FetchFailed() from None

    soup = BeautifulSoup(content, "html.parser", from_encoding=charset)
    return {
        "title": extract_title(soup),
        "description": extract_description(soup),
        "favicon": extract_favicon(soup, final_url),
    }
