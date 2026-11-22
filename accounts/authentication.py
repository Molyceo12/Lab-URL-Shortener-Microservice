"""JWT auth that also refuses access tokens revoked at logout."""

from typing import Any

from redis.exceptions import RedisError
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from accounts.services.tokens import is_revoked
from url_shortener.exceptions import ServiceUnavailable


class RevocableJWTAuthentication(JWTAuthentication):
    """simplejwt's checks, then Redis: revoked → 401, Redis down → 503."""

    def get_validated_token(self, raw_token: bytes) -> Any:
        """Runs on every request with a token."""
        token = super().get_validated_token(raw_token)
        try:
            revoked = is_revoked(token["jti"])
        except RedisError:
            raise ServiceUnavailable() from None
        if revoked:
            raise InvalidToken("Token has been revoked.")
        return token
