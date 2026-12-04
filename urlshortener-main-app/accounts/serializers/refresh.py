"""Input for ``POST /api/v1/auth/refresh/``."""

from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from accounts.utils.messages import REFRESH_MESSAGE


# Only validates and returns a token: no create() or update().
class RefreshSerializer(TokenRefreshSerializer):  # pylint: disable=abstract-method
    """A ``refresh`` token → new token cookies, with a message."""

    message = serializers.CharField(read_only=True)

    def get_fields(self) -> dict[str, Any]:
        """No ``access`` in Swagger: the new token goes in a cookie."""
        fields: dict[str, Any] = super().get_fields()
        fields.pop("access")
        return fields

    def validate(self, attrs: dict[str, Any]) -> dict[str, str]:
        """simplejwt's view returns what this returns, so the message goes in here."""
        return {"message": REFRESH_MESSAGE, **super().validate(attrs)}
