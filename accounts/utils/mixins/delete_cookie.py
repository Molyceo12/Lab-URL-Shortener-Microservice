"""Delete the refresh-token cookie."""

from typing import Any

from rest_framework import generics
from rest_framework.request import Request

from accounts.utils.mixins.read_cookie import COOKIE


class DeleteRefreshCookieMixin(generics.GenericAPIView[Any]):
    """After a successful logout, the browser drops the cookie."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only on 200, so a failed logout keeps the session."""
        if response.status_code == 200:
            response.delete_cookie(**COOKIE)
        return super().finalize_response(request, response, *args, **kwargs)
