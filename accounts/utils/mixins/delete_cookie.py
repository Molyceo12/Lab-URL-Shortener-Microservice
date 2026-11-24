"""Delete the token cookies."""

from typing import Any

from rest_framework import generics
from rest_framework.request import Request

from accounts.utils.cookies import ACCESS_COOKIE, REFRESH_COOKIE


class DeleteTokenCookiesMixin(generics.GenericAPIView[Any]):
    """After a successful logout, the browser drops both cookies."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only on 200, so a failed logout keeps the session."""
        if response.status_code == 200:
            response.delete_cookie(**REFRESH_COOKIE)
            response.delete_cookie(**ACCESS_COOKIE)
        return super().finalize_response(request, response, *args, **kwargs)
