"""JWT auth that also refuses access tokens revoked at logout."""

from typing import Any

from redis.exceptions import RedisError
from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from accounts.services.tokens import is_revoked
from url_shortener.exceptions import ServiceUnavailable
from url_shortener.utils.concurrency import run_together


def check_not_revoked(token: Any) -> None:
    """Revoked → 401, Redis down → 503."""
    try:
        revoked = is_revoked(token["jti"])
    except RedisError:
        raise ServiceUnavailable() from None
    if revoked:
        raise InvalidToken("Token has been revoked.")


class RevocableJWTAuthentication(JWTAuthentication):
    """simplejwt's checks; then the Redis check and the user lookup run together."""

    def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        """Both only need the checked token; the revoked error wins over the user's."""
        header = self.get_header(request)
        raw_token = None if header is None else self.get_raw_token(header)
        if raw_token is None:
            return None
        token = self.get_validated_token(raw_token)
        _, user = run_together(
            lambda: check_not_revoked(token), lambda: self.get_user(token)
        )
        return user, token
