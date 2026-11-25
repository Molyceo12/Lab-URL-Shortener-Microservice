"""Read the refresh token from its HttpOnly cookie."""

from typing import Any

from rest_framework import generics

from accounts.utils.cookies import REFRESH_COOKIE


class ReadRefreshCookieMixin(generics.GenericAPIView[Any]):
    """No ``refresh`` in the body: the serializer gets the cookie's value."""

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        """Add the cookie to the request data before validation."""
        cookie = self.request.COOKIES.get(REFRESH_COOKIE["key"])
        if cookie and "data" in kwargs and "refresh" not in kwargs["data"]:
            kwargs["data"] = {**kwargs["data"], "refresh": cookie}
        return super().get_serializer(*args, **kwargs)
