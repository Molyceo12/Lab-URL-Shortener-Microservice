"""A ``message`` field: fixed text shown in a success body."""

from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers


@extend_schema_field(OpenApiTypes.STR)
class MessageField(serializers.Field):  # type: ignore[type-arg]
    """Always shows ``text``; reads nothing from the object, never taken as input."""

    def __init__(self, text: str, **kwargs: Any) -> None:
        self.text = text
        super().__init__(read_only=True, source="*", **kwargs)

    def to_representation(self, value: Any) -> str:
        """The fixed text, whatever the object is."""
        return self.text

    def to_internal_value(self, data: Any) -> Any:
        """Never called: the field is read-only, so input skips it."""
        raise NotImplementedError
