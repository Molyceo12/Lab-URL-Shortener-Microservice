"""Check for the expiry date."""

from datetime import datetime

from django.utils import timezone
from rest_framework import serializers


def check_future(value: datetime | None) -> None:
    """An expiry must be in the future."""
    if value is not None and value <= timezone.now():
        raise serializers.ValidationError("Must be in the future.")
