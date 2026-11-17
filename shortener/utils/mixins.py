"""Let a viewset choose its serializer and success message per action from fields."""

from typing import Any

from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from shortener.models import ShortURL
from shortener.services.lookup import get_by_code_or_alias


class ActionMixin(viewsets.GenericViewSet):  # type: ignore[type-arg]
    """``serializer_classes`` and ``action_messages`` are keyed by action.

    An action missing from ``serializer_classes`` uses ``serializer_class``.
    """

    serializer_classes: dict[str, Any] = {}
    action_messages: dict[str, str] = {}

    def get_serializer_class(self) -> Any:
        """The serializer for this action, else the default one."""
        return self.serializer_classes.get(
            str(self.action), super().get_serializer_class()
        )

    @property
    def success_messages(self) -> dict[str, str]:
        """List and one URL are both GET, so the renderer gets this action's text."""
        return {
            str(self.request.method): self.action_messages.get(str(self.action), "")
        }


class CodeOrAliasMixin:
    """``<short_code>`` in the path may also be a custom alias."""

    def get_object(self) -> ShortURL:
        """One query for the code or the alias; then the object permissions run."""
        return get_by_code_or_alias(self)


class ResubmitMixin:
    """POSTing a long URL the owner already has updates it: 200, not 201."""

    def create(self: Any, request: Any, *args: Any, **kwargs: Any) -> Response:
        """201 for a new row; 200 and the "updated" message for the owner's row."""
        response: Response = mixins.CreateModelMixin.create(
            self, request, *args, **kwargs
        )
        if self.created_row.resubmitted:
            response.status_code = status.HTTP_200_OK
            # ActionMixin picks the success message by action.
            self.action = "resubmitted"
        return response

    def perform_create(self: Any, serializer: Any) -> None:
        """Save, and keep the row so ``create`` can tell new from resubmitted."""
        self.created_row = serializer.save()
