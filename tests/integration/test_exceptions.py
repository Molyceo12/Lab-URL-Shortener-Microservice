"""Tests for the JSON error on a crash."""

from unittest.mock import MagicMock

import pytest
from django.db import DatabaseError
from django.test import Client

from tests.helpers import owner

SERVER_ERROR = {
    "status_code": 500,
    "message": "Internal server error.",
    "detail": "Internal server error.",
}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("target", "call"),
    [
        (
            "shortener.serializers.short_url.create_short_url",
            ("post", "/api/v1/urls/"),
        ),
        ("shortener.services.redirect.ShortURL.objects.filter", ("get", "/abc1234/")),
    ],
)
def test_crash_returns_json_500_and_logs(
    auth_client: Client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    target: str,
    call: tuple[str, str],
) -> None:
    """A database error in the API or the redirect → JSON 500 + logged traceback."""
    # A fake database call that fails, and remembers it was called.
    data = {"original_url": "https://example.com/", "owner": owner().pk}
    crash = MagicMock(side_effect=DatabaseError("database is down"))
    monkeypatch.setattr(target, crash)
    method, path = call
    response = getattr(auth_client, method)(path, data)
    crash.assert_called_once()
    assert response.status_code == 500
    assert response.json() == SERVER_ERROR
    assert "Unhandled error" in caplog.text
    assert "database is down" in caplog.text
