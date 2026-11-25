"""DRF's error handler: security warnings for 401/403/429, a logged JSON 500."""

import logging
from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)

SERVER_ERROR = "Internal server error."
SECURITY_STATUSES = {401, 403, 429}


def _log_security_warning(response: Response, context: dict[str, Any]) -> None:
    """One WARNING per refused request; never the body (it may hold a password)."""
    request = context["request"]
    logger.warning(
        "Security: %s %s refused with %s",
        request.method,
        request.path,
        response.status_code,
        extra={
            "status": response.status_code,
            "method": request.method,
            "path": request.path,
            "ip": request.META.get("REMOTE_ADDR"),
            # A failed token check leaves an anonymous user, so this never raises.
            "user": request.user.pk,
            "detail": str(response.data.get("detail", "")),
        },
    )


def json_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """DRF's own error body; any other error is logged and becomes a JSON 500."""
    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled error in %s", context.get("view"), exc_info=exc)
        return Response({"detail": SERVER_ERROR}, status=500)
    if response.status_code in SECURITY_STATUSES:
        _log_security_warning(response, context)
    return response
