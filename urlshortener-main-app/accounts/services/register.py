"""Create an account."""

from typing import Any

from django.db import IntegrityError, transaction
from rest_framework import serializers

from accounts.models import User
from accounts.utils.messages import EMAIL_TAKEN, USERNAME_TAKEN


def register_user(**data: Any) -> User:
    """``create_user`` saves the password hashed, never as plain text.

    Two sign-ups at the same moment can both pass the email check; the
    database's unique rule then stops the second one → 400, not a crash.
    """
    try:
        with transaction.atomic():
            return User.objects.create_user(**data)
    except IntegrityError:
        if User.objects.filter(email__iexact=data["email"]).exists():
            raise serializers.ValidationError({"email": [EMAIL_TAKEN]}) from None
        raise serializers.ValidationError({"username": [USERNAME_TAKEN]}) from None
