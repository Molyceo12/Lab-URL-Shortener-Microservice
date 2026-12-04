"""Clicks of one day."""

from typing import Any

from rest_framework import serializers


class DayClicksSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """One day and its number of clicks."""

    day = serializers.DateField()
    total = serializers.IntegerField()
