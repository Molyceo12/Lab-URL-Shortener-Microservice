"""Let a viewset choose its serializer and success message per action from fields."""

from typing import Any

from rest_framework import generics, viewsets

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


class CodeOrAliasMixin(generics.GenericAPIView):  # type: ignore[type-arg]
    """``<short_code>`` in the path may also be a custom alias."""

    def get_object(self) -> ShortURL:
        """One query for the code or the alias; then the object permissions run."""
        return get_by_code_or_alias(self)
