"""Errors in the shared shape: ``{"status_code", "message", "detail"}``.

DRF errors are wrapped by ``EnvelopeJSONRenderer``.
"""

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


class WrongLogin(APIException):
    """401 for a wrong email or password.

    DRF turns its own ``AuthenticationFailed`` into 403 when no auth scheme is
    set, so login raises this instead.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Wrong email or password."


class Gone(APIException):
    """410: the resource existed but is no longer available, e.g. expired."""

    status_code = status.HTTP_410_GONE
    default_detail = "Gone."


def json_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Keep only DRF's error ``detail``; the renderer adds the rest.

    Field errors stay a dict, e.g. ``{"original_url": ["Enter a valid URL."]}``.
    Any other error (a bug, the database down) is logged and becomes a 500.
    """
    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled error in %s", context.get("view"), exc_info=exc)
        return Response(SERVER_ERROR, status=500)
    data = response.data
    if isinstance(data, dict) and "detail" in data:
        response.data = data["detail"]
    return response


# Only describes the error body for Swagger; it never saves anything.
class ErrorSerializer(serializers.Serializer[Any]):  # pylint: disable=abstract-method
    """Shape of every error, for the Swagger docs."""

    status_code = serializers.IntegerField()
    message = serializers.CharField()
    detail = serializers.JSONField()
