"""Mixins for account views that act on the logged-in user."""

from typing import Any

from rest_framework.request import Request
from rest_framework.response import Response


class CurrentUserUpdateMixin:
    """Update the logged-in user with ``POST``; the URL has no user id."""

    def get_object(self: Any) -> Any:
        """The user who sent the token."""
        return self.request.user

    def post(self: Any, request: Request, *args: Any, **kwargs: Any) -> Response:
        """The API spec says ``POST``, so it runs DRF's update."""
        response: Response = self.update(request, *args, **kwargs)
        return response
