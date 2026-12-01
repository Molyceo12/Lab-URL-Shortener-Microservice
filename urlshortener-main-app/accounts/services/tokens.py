"""Revoked access tokens, kept in Redis until they expire."""

import time

from django_redis import get_redis_connection
from rest_framework_simplejwt.tokens import Token


def _key(jti: str) -> str:
    """The Redis key of a revoked access token."""
    return f"revoked:{jti}"


def revoke_access(token: Token) -> None:
    """Ban the access token until its ``exp``; Redis then deletes the key.

    Talks to Redis directly: the cache hides Redis errors, and this must not.
    """
    seconds = int(token["exp"] - time.time())
    if seconds > 0:
        get_redis_connection("default").set(_key(token["jti"]), 1, ex=seconds)


def is_revoked(jti: str) -> bool:
    """True when this access token was logged out."""
    return bool(get_redis_connection("default").exists(_key(jti)))
