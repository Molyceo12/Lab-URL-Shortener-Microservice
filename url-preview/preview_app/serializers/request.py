"""The preview request: one public http(s) URL."""

from typing import Any
from urllib.parse import urlparse

from rest_framework import serializers

from preview_app.utils.constants import ALLOWED_SCHEMES
from preview_app.validations.url import check_public_url


class PreviewRequestSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """``{"url": "https://..."}``; only http and https."""

    url = serializers.URLField(max_length=2048)

    def validate_url(self, value: str) -> str:
        """Only http and https, and only public hosts (SSRF guard)."""
        if urlparse(value).scheme.lower() not in ALLOWED_SCHEMES:
            raise serializers.ValidationError("Only http and https URLs are allowed.")
        check_public_url(value)
        return value
