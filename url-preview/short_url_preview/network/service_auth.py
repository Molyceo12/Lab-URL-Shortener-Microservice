"""Only trusted services may call: ``Authorization: Bearer <RS256 JWT>``."""

import jwt
from django.conf import settings
from rest_framework.authentication import get_authorization_header
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class ServiceTokenRequired(BasePermission):
    """A JWT signed by the trusted issuer for this service; else 403."""

    message = "Missing or invalid service token."

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Valid signature, issuer, audience and expiry."""
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0].lower() != b"bearer":
            return False
        try:
            jwt.decode(
                parts[1],
                settings.SERVICE_JWT_PUBLIC_KEY,
                algorithms=["RS256"],
                audience=settings.SERVICE_NAME,
                issuer=settings.TRUSTED_ISSUER,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except jwt.PyJWTError:
            return False
        return True
