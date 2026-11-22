"""Send a new refresh token in an HttpOnly cookie, out of JavaScript's reach."""

from typing import Any

from django.conf import settings
from rest_framework import generics
from rest_framework.request import Request
from rest_framework_simplejwt.settings import api_settings

from accounts.utils.mixins.read_cookie import COOKIE


class SetRefreshCookieMixin(generics.GenericAPIView[Any]):
    """Moves ``refresh`` from a successful response's JSON into the cookie."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only on 200: on errors ``refresh`` is a field error, not a token."""
        ok = response.status_code == 200
        refresh = response.data.pop("refresh", None) if ok else None
        if refresh:
            lifetime = api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()
            response.set_cookie(
                value=refresh,
                max_age=int(lifetime),
                httponly=True,
                secure=settings.SESSION_COOKIE_SECURE,
                **COOKIE,
            )
        return super().finalize_response(request, response, *args, **kwargs)
