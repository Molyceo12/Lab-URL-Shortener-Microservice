"""Request and response shapes of the preview endpoint."""

from typing import Any
from urllib.parse import urlparse

from rest_framework import serializers

from preview_app.utils.constants import ALLOWED_SCHEMES


class PreviewRequestSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """``{"url": "https://..."}``; only http and https."""

    url = serializers.URLField(max_length=2048)

    def validate_url(self, value: str) -> str:
        """Refuse ``ftp://``, ``file://`` and other schemes."""
        if urlparse(value).scheme.lower() not in ALLOWED_SCHEMES:
            raise serializers.ValidationError("Only http and https URLs are allowed.")
        return value


class PreviewResponseSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """``{"title", "description", "favicon"}``."""

    title = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    favicon = serializers.URLField(allow_blank=True)


class ErrorSerializer(serializers.Serializer[Any]):  # pylint: disable=abstract-method
    """``{"detail": "..."}``, the body of 415 and 502 errors."""

    detail = serializers.CharField()
