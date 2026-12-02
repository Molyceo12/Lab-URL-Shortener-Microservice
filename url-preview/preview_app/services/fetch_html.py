"""Download a page's HTML, retrying transient failures."""

from urllib.parse import urljoin

import requests
from django.conf import settings
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from preview_app.exceptions import FetchFailed, NotHTML, is_transient
from preview_app.utils.constants import HEADERS, MAX_CONTENT_BYTES, MAX_REDIRECTS
from preview_app.validations.url import check_public_url


@retry(
    retry=retry_if_exception(is_transient),
    stop=stop_after_attempt(settings.FETCH_ATTEMPTS),
    wait=wait_exponential(multiplier=settings.FETCH_BACKOFF),
    reraise=True,
)
def fetch_html(url: str) -> tuple[bytes, str | None, str]:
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
