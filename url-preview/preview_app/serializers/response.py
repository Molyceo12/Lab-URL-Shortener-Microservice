"""The preview response: a page's title, description and favicon."""

from typing import Any

from rest_framework import serializers


class PreviewResponseSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """``{"title", "description", "favicon"}``."""

    title = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    favicon = serializers.URLField(allow_blank=True)
