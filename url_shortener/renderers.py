"""JSON with the view's success ``message`` as the first field of the body."""

from collections.abc import Mapping
from typing import Any

from rest_framework.renderers import JSONRenderer


def success_message(context: Mapping[str, Any]) -> str:
    """The view's text for this method, only for a success (below 400)."""
    request, response = context.get("request"), context["response"]
    if request is None or response.status_code >= 400:
        return ""
    messages = getattr(context.get("view"), "success_messages", {})
    return str(messages.get(request.method, ""))


class MessageJSONRenderer(JSONRenderer):
    """Adds ``"message"`` first, e.g. ``{"message": "Short URL created.", ...}``.

    A view sets the text per method: ``success_messages = {"POST": "..."}``.
    Errors and bodies that aren't objects are left exactly as DRF made them.
    """

    def render(
        self,
        data: Any,
        accepted_media_type: str | None = None,
        renderer_context: Mapping[str, Any] | None = None,
    ) -> bytes:
        """``{"message": ..., **data}`` when the view has a message for it."""
        context = renderer_context or {}
        if context.get("response") is not None and isinstance(data, dict):
            message = success_message(context)
            if message:
                data = {"message": message, **data}
        body: bytes = super().render(data, accepted_media_type, renderer_context)
        return body
