"""Checks for a new password."""

from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import User


def check_password_rules(attrs: dict[str, Any]) -> None:
    """Django's password rules, e.g. not too short, not like the email → 400."""
    user = User(email=attrs["email"], username=attrs["username"])
    try:
        validate_password(attrs["password"], user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"password": error.messages}) from error
