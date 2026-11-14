"""A POST that only checks its input and answers 200, e.g. a login."""

from typing import Any

from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response


class CheckMixin(generics.GenericAPIView):  # type: ignore[type-arg]
    """DRF's only built-in POST creates and answers 201; this one checks only."""

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """Validate, then send back the serializer's output with 200."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)
