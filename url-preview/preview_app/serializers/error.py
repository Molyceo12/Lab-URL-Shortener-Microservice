"""The body of every error response."""

from typing import Any

from rest_framework import serializers


class ErrorSerializer(serializers.Serializer[Any]):  # pylint: disable=abstract-method
    """``{"detail": "..."}``, the body of 415, 502 and 503 errors."""

    detail = serializers.CharField()
