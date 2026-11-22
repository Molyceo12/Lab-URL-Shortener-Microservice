"""The refresh token in an HttpOnly cookie, out of JavaScript's reach."""

from typing import Any

from django.conf import settings
from rest_framework import generics
from rest_framework.request import Request
from rest_framework_simplejwt.settings import api_settings

COOKIE = {"key": "refresh", "path": "/api/v1/auth/", "samesite": "Strict"}


class RefreshCookieMixin(generics.GenericAPIView[Any]):
    """Login and refresh set the cookie; logout deletes it."""

    clears_refresh_cookie = False

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        """No ``refresh`` in the body: use the cookie."""
        cookie = self.request.COOKIES.get(COOKIE["key"])
        if cookie and "data" in kwargs and "refresh" not in kwargs["data"]:
            kwargs["data"] = {**kwargs["data"], "refresh": cookie}
        return super().get_serializer(*args, **kwargs)

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """On success: move a new refresh token into the cookie; logout deletes it."""
        if response.status_code == 200:
            refresh = response.data.pop("refresh", None)
            if refresh:
                lifetime = api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()
                response.set_cookie(
                    value=refresh,
                    max_age=int(lifetime),
                    httponly=True,
                    secure=settings.SESSION_COOKIE_SECURE,
                    **COOKIE,
                )
            elif self.clears_refresh_cookie:
                response.delete_cookie(**COOKIE)
        return super().finalize_response(request, response, *args, **kwargs)
