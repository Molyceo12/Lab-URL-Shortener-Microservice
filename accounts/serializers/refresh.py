"""Input for ``POST /api/v1/auth/refresh/``."""

from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from accounts.utils.messages import REFRESH_MESSAGE


# Only validates and returns a token: no create() or update().
class RefreshSerializer(TokenRefreshSerializer):  # pylint: disable=abstract-method
    """A ``refresh`` token → a new ``access`` token, with a message."""

    message = serializers.CharField(read_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, str]:
        """simplejwt's view returns what this returns, so the message goes in here."""
        return {"message": REFRESH_MESSAGE, **super().validate(attrs)}
