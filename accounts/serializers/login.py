"""Input for ``POST /api/v1/auth/login/``."""

from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.utils.messages import LOGIN_MESSAGE


# Only validates and returns tokens: no create() or update().
class LoginSerializer(TokenObtainPairSerializer):  # pylint: disable=abstract-method
    """Email + password → access and refresh tokens.

    Emails are saved lowercase, so ``Ann@Example.com`` must log in too.
    """

    # Output only, so Swagger shows what login returns.
    message = serializers.CharField(read_only=True)
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, str]:
        """Lowercase the email, then let simplejwt check the password.

        simplejwt's view returns what this returns, so the message goes in here.
        """
        attrs[self.username_field] = attrs[self.username_field].lower()
        return {"message": LOGIN_MESSAGE, **super().validate(attrs)}
