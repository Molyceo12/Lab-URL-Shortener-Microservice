"""Let a viewset choose its serializer per action, find URLs by code or alias,
and answer 200 when a long URL is resubmitted."""

from typing import Any

from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from shortener.models import ShortURL
from shortener.services.lookup import get_by_code_or_alias


class ActionMixin(viewsets.GenericViewSet):  # type: ignore[type-arg]
    """``serializer_classes`` is keyed by action; a missing one uses
    ``serializer_class``."""

    serializer_classes: dict[str, Any] = {}

    def get_serializer_class(self) -> Any:
        """The serializer for this action, else the default one."""
        return self.serializer_classes.get(
            str(self.action), super().get_serializer_class()
        )


class CodeOrAliasMixin:
    """``<short_code>`` in the path may also be a custom alias."""

    def get_object(self) -> ShortURL:
        """One query for the code or the alias; then the object permissions run."""
        return get_by_code_or_alias(self)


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
