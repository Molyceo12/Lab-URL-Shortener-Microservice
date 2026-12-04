"""Input for ``POST /api/v1/auth/logout/``."""

from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.services.logout import logout
from accounts.utils.messages import LOGGED_OUT, NOT_YOUR_TOKEN


# Only validates and logs out: no create() or update().
class LogoutSerializer(serializers.Serializer[Any]):  # pylint: disable=abstract-method
    """Your ``refresh`` token → both tokens stop working."""

    refresh = serializers.CharField(write_only=True)
    message = serializers.CharField(read_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, str]:
        """Bad or used refresh → 401 (simplejwt's view); someone else's → 400."""
        request = self.context["request"]
        refresh = RefreshToken(attrs["refresh"])
        if str(refresh["user_id"]) != str(request.user.pk):
            raise serializers.ValidationError({"refresh": [NOT_YOUR_TOKEN]})
        logout(request.auth, refresh)
        return {"message": LOGGED_OUT}
