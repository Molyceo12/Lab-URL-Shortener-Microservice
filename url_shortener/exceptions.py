"""Our own API errors, and a 500 that is logged instead of an HTML page."""

import logging
from typing import Any

from rest_framework import serializers, status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)

SERVER_ERROR = "Internal server error."


class Conflict(APIException):
    """409: the value is already used, e.g. a taken custom alias."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Conflict."


class Gone(APIException):
    """410: the resource existed but is no longer available, e.g. expired."""

    status_code = status.HTTP_410_GONE
    default_detail = "Gone."


def json_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """DRF's own error body, e.g. ``{"detail": "Not found."}`` or field errors.

    Any other error (a bug, the database down) is logged and becomes a JSON 500.
    """
    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled error in %s", context.get("view"), exc_info=exc)
        return Response({"detail": SERVER_ERROR}, status=500)
    return response


# Only describes the error body for Swagger; it never saves anything.
class ErrorSerializer(serializers.Serializer[Any]):  # pylint: disable=abstract-method
    """Shape of an error for the Swagger docs (field errors list each field)."""

    detail = serializers.CharField()
