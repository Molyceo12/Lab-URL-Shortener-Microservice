"""Send the tokens in HttpOnly cookies only, out of JavaScript's reach."""

from typing import Any

from django.conf import settings
from rest_framework import generics
from rest_framework.request import Request
from rest_framework_simplejwt.settings import api_settings

from accounts.utils.cookies import ACCESS_COOKIE, REFRESH_COOKIE


class SetTokenCookiesMixin(generics.GenericAPIView[Any]):
    """``access`` and ``refresh`` move from the JSON into their cookies."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only on 200: on errors ``refresh`` is a field error, not a token."""
        if response.status_code == 200:
            lifetimes = {
                "access": api_settings.ACCESS_TOKEN_LIFETIME,
                "refresh": api_settings.REFRESH_TOKEN_LIFETIME,
            }
            # Same name and path each time, so a refresh replaces the old cookies.
            for cookie in (ACCESS_COOKIE, REFRESH_COOKIE):
                token = response.data.pop(cookie["key"], None)
                if token:
                    response.set_cookie(
                        value=token,
                        max_age=int(lifetimes[cookie["key"]].total_seconds()),
                        httponly=True,
                        secure=settings.SESSION_COOKIE_SECURE,
                        **cookie,
                    )
        return super().finalize_response(request, response, *args, **kwargs)
