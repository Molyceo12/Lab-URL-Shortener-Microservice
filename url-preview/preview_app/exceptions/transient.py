"""Which fetch errors are worth retrying and counting against a domain."""

import requests


def is_transient(exc: BaseException) -> bool:
    """Connection error, timeout or 5xx: the site may recover. 4xx won't."""
    if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
        return True
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code >= 500
    return False
