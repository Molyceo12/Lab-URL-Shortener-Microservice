"""Serializers that only describe responses for Swagger; they never save anything."""

from typing import Any

from rest_framework import serializers

from shortener.serializers.short_url import ShortURLSerializer


class ShortURLCreatedSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """The success body: status code, message and the short URL as ``detail``."""

    status_code = serializers.IntegerField()
    message = serializers.CharField()
    detail = ShortURLSerializer()
