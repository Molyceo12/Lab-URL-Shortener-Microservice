"""Clicks from one referrer."""

from typing import Any

from rest_framework import serializers


class ReferrerClicksSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """One page visitors came from and its number of clicks."""

    referrer = serializers.CharField()
    total = serializers.IntegerField()
