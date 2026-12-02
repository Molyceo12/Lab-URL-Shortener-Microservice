"""API errors the preview endpoint can return."""

from rest_framework import status
from rest_framework.exceptions import APIException


class NotHTML(APIException):
    """415: the URL answered, but not with an HTML page."""

    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    default_detail = "The URL is not an HTML page."
    default_code = "not_html"


class FetchFailed(APIException):
    """502: the URL couldn't be reached or answered with an error."""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The URL couldn't be fetched."
    default_code = "fetch_failed"


class DomainUnavailable(APIException):
    """503: the domain keeps failing, so it isn't fetched for a while."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "This domain keeps failing; try again later."
    default_code = "domain_unavailable"


class BlockedURL(APIException):
    """400: the host is, or resolves to, a local or private address (SSRF)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Local or private addresses are refused."
    default_code = "blocked_url"
