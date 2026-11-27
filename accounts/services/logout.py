"""Log out: revoke the access token, blacklist the refresh token."""

from redis.exceptions import RedisError
from rest_framework_simplejwt.tokens import RefreshToken, Token

from accounts.services.tokens import revoke_access
from url_shortener.exceptions import ServiceUnavailable


def logout(access: Token, refresh: RefreshToken) -> None:
    """Access first: if Redis is down, nothing is changed and the user gets 503."""
    try:
        revoke_access(access)
    except RedisError:
        raise ServiceUnavailable() from None
    refresh.blacklist()
