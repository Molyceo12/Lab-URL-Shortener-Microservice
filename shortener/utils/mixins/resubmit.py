"""Answer 200 when a long URL the owner already has is POSTed again."""

from typing import Any

from rest_framework import mixins, status
from rest_framework.response import Response


class ResubmitMixin:
    """POSTing a long URL the owner already has updates it: 200, not 201."""

    def create(self: Any, request: Any, *args: Any, **kwargs: Any) -> Response:
        """201 for a new row; 200 for the owner's row (its message says updated)."""
        response: Response = mixins.CreateModelMixin.create(
            self, request, *args, **kwargs
        )
        if self.created_row.resubmitted:
            response.status_code = status.HTTP_200_OK
        return response

    def perform_create(self: Any, serializer: Any) -> None:
        """Save, and keep the row so ``create`` can tell new from resubmitted."""
        self.created_row = serializer.save()
