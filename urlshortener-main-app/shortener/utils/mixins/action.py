"""Choose a viewset's serializer per action from a field."""

from typing import Any

from rest_framework import viewsets


class ActionMixin(viewsets.GenericViewSet):  # type: ignore[type-arg]
    """``serializer_classes`` is keyed by action; a missing one uses
    ``serializer_class``."""

    serializer_classes: dict[str, Any] = {}

    def get_serializer_class(self) -> Any:
        """The serializer for this action, else the default one."""
        return self.serializer_classes.get(
            str(self.action), super().get_serializer_class()
        )
