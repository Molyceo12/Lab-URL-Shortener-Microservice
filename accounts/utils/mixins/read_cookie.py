"""Read the refresh token from its HttpOnly cookie."""

from typing import Any

from rest_framework import generics

COOKIE = {"key": "refresh", "path": "/api/v1/auth/", "samesite": "Strict"}


class ReadRefreshCookieMixin(generics.GenericAPIView[Any]):
    """No ``refresh`` in the body: the serializer gets the cookie's value."""

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        """Add the cookie to the request data before validation."""
        cookie = self.request.COOKIES.get(COOKIE["key"])
        if cookie and "data" in kwargs and "refresh" not in kwargs["data"]:
            kwargs["data"] = {**kwargs["data"], "refresh": cookie}
        return super().get_serializer(*args, **kwargs)
