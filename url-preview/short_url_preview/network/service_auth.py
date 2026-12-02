"""Only trusted services may call: ``Authorization: Bearer <RS256 JWT>``."""

from dataclasses import dataclass
from typing import Any

import jwt
from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request


@dataclass(frozen=True)
class Service:
    """The calling service, in place of a user."""

    name: str
    is_authenticated: bool = True


class ServiceJWTAuthentication(BaseAuthentication):
    """Accept a JWT signed by the trusted issuer for this service; else 401."""

    def authenticate(self, request: Request) -> tuple[Service, dict[str, Any]] | None:
        """``None`` without a Bearer header; ``AuthenticationFailed`` if invalid."""
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0].lower() != b"bearer":
            return None
        try:
            claims: dict[str, Any] = jwt.decode(
                parts[1],
                settings.SERVICE_JWT_PUBLIC_KEY,
                algorithms=["RS256"],
                audience=settings.SERVICE_NAME,
                issuer=settings.TRUSTED_ISSUER,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except jwt.PyJWTError:
            raise AuthenticationFailed("Invalid service token.") from None
        return Service(claims["iss"]), claims

    def authenticate_header(self, request: Request) -> str:
        """Makes a missing token a 401, not a 403."""
        return 'Bearer realm="services"'


class ServiceJWTScheme(OpenApiAuthenticationExtension):  # type: ignore[no-untyped-call]
    """Shows the Bearer token in Swagger."""

    target_class = ServiceJWTAuthentication
    name = "serviceJWT"

    def get_security_definition(self, auto_schema: Any) -> dict[str, str]:
        """HTTP bearer with a JWT."""
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
