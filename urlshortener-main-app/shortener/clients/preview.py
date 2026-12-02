"""Ask the preview service for a page's title, description and favicon."""

import logging

import httpx
import jwt
import pybreaker
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from url_shortener.network.circuit_breaker import SharedBreaker
from url_shortener.network.service_token import service_token
from url_shortener.network.services import PREVIEW_METADATA_PATH, service_url

logger = logging.getLogger(__name__)

TIMEOUT = 5
ATTEMPTS = 3
BACKOFF = 0.5

breaker = SharedBreaker("preview", fail_max=3)


@retry(
    retry=retry_if_exception_type(httpx.TransportError),
    stop=stop_after_attempt(ATTEMPTS),
    wait=wait_exponential(multiplier=BACKOFF),
    reraise=True,
)
def _post_with_retry(url: str, token: str) -> httpx.Response:
    """POST the URL; 3 attempts in all, waiting 0.5 s then 1 s between them."""
    return httpx.post(
        service_url("preview", PREVIEW_METADATA_PATH),
        json={"url": url},
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )


def fetch_preview(url: str) -> dict[str, str] | None:
    """The page's preview, or ``None`` if the service can't give one."""
    try:
        token = service_token("preview")
        response = breaker.call(_post_with_retry, url, token)
        response.raise_for_status()
    except pybreaker.CircuitBreakerError:
        return None
    except (httpx.HTTPError, jwt.PyJWTError):
        logger.warning("Preview failed for %s", url, exc_info=True)
        return None
    preview: dict[str, str] = response.json()
    return preview
