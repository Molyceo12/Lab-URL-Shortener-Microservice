"""Tests for the success ``message`` the renderer puts first in the body."""

import json
from types import SimpleNamespace

from rest_framework.response import Response

from url_shortener.renderers import MessageJSONRenderer


def _render(data: object, status: int, method: str = "POST") -> bytes:
    """Render ``data`` as a view with ``{"POST": "Done."}`` would."""
    context = {
        "response": Response(data, status=status),
        "request": SimpleNamespace(method=method),
        "view": SimpleNamespace(success_messages={"POST": "Done."}),
    }
    return MessageJSONRenderer().render(data, renderer_context=context)


def test_success_body_starts_with_the_message() -> None:
    """``{"x": 1}`` → ``{"message": "Done.", "x": 1}``, message first."""
    body = json.loads(_render({"x": 1}, 201))
    assert body == {"message": "Done.", "x": 1}
    assert next(iter(body)) == "message"


def test_errors_no_message_and_empty_bodies_are_left_alone() -> None:
    """Errors keep DRF's body; no text for the method or 204 → unchanged."""
    assert json.loads(_render({"detail": "Nope."}, 400)) == {"detail": "Nope."}
    assert json.loads(_render({"x": 1}, 200, method="GET")) == {"x": 1}
    assert _render(None, 204) == b""
    assert json.loads(MessageJSONRenderer().render({"x": 1})) == {"x": 1}
