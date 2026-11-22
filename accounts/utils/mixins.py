"""Mixins for account views: the logged-in user, and the refresh-token cookie."""

from typing import Any

from django.conf import settings
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.settings import api_settings

REFRESH_COOKIE = "refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth/"


class CurrentUserUpdateMixin:
    """Update the logged-in user with ``POST``; the URL has no user id."""

    def get_object(self: Any) -> Any:
        """The user who sent the token."""
        return self.request.user

    def post(self: Any, request: Request, *args: Any, **kwargs: Any) -> Response:
        """The API spec says ``POST``, so it runs DRF's update."""
        response: Response = self.update(request, *args, **kwargs)
        return response


class RefreshCookieMixin(generics.GenericAPIView[Any]):
    """The refresh token goes in an HttpOnly cookie, so JavaScript can't steal it."""

    clears_refresh_cookie = False

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        """No ``refresh`` in the body: take it from the cookie."""
        data = kwargs.get("data")
        cookie = self.request.COOKIES.get(REFRESH_COOKIE)
        if data is not None and "refresh" not in data and cookie:
            kwargs["data"] = {**data, "refresh": cookie}
        return super().get_serializer(*args, **kwargs)

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Move a new refresh token from the body to the cookie; logout deletes it."""
        ok = response.status_code == 200 and isinstance(response.data, dict)
        # On errors "refresh" is a field error, not a token.
        refresh = response.data.pop("refresh", None) if ok else None
        if refresh:
            response.set_cookie(
                REFRESH_COOKIE,
                refresh,
                max_age=int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
                path=REFRESH_COOKIE_PATH,
                httponly=True,
                secure=settings.SESSION_COOKIE_SECURE,
                samesite="Strict",
            )
        elif ok and self.clears_refresh_cookie:
            response.delete_cookie(
                REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, samesite="Strict"
            )
        return super().finalize_response(request, response, *args, **kwargs)
