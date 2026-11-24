"""Send the tokens in HttpOnly cookies, out of JavaScript's reach."""

from typing import Any

from django.conf import settings
from rest_framework import generics
from rest_framework.request import Request
from rest_framework_simplejwt.settings import api_settings

from accounts.utils.cookies import ACCESS_COOKIE, REFRESH_COOKIE


class SetTokenCookiesMixin(generics.GenericAPIView[Any]):
    """``refresh`` moves from the JSON into its cookie; ``access`` is copied to one."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only on 200: on errors ``refresh`` is a field error, not a token."""
        if response.status_code == 200:
            refresh = response.data.pop("refresh", None)
            if refresh:
                _set(
                    response,
                    refresh,
                    api_settings.REFRESH_TOKEN_LIFETIME,
                    REFRESH_COOKIE,
                )
            access = response.data.get("access")
            if access:
                # Same name and path, so a refresh replaces the expired cookie.
                _set(
                    response, access, api_settings.ACCESS_TOKEN_LIFETIME, ACCESS_COOKIE
                )
        return super().finalize_response(request, response, *args, **kwargs)


def _set(response: Any, value: str, lifetime: Any, cookie: dict[str, str]) -> None:
    """One HttpOnly cookie that expires with its token."""
    response.set_cookie(
        value=value,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        **cookie,
    )
