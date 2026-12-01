"""Clicks of one country."""

from typing import Any

from rest_framework import serializers


class CountryClicksSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """One country and its number of clicks (empty country: unknown)."""

    country = serializers.CharField()
    total = serializers.IntegerField()
