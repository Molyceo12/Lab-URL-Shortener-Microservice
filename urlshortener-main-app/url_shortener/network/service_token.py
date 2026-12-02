"""Short-lived JWTs this app signs to prove itself to other services."""

import time

import jwt
from django.conf import settings


def service_token(audience: str) -> str:
    """A token for ``audience``, valid ``SERVICE_TOKEN_TTL`` seconds; no user data."""
    now = int(time.time())
    claims = {
        "iss": settings.SERVICE_NAME,
        "aud": audience,
        "iat": now,
        "exp": now + settings.SERVICE_TOKEN_TTL,
    }
    return jwt.encode(claims, settings.SERVICE_JWT_PRIVATE_KEY, algorithm="RS256")
