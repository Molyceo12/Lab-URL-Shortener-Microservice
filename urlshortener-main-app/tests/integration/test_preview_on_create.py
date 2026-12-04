"""A new short URL gets its title, description and favicon from the preview service."""

from typing import Any
from unittest.mock import ANY, MagicMock

import httpx
import jwt
import pybreaker
import pytest
from django.conf import settings as django_settings
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError

from shortener.clients.preview import fetch_preview
from shortener.models import ShortURL
from url_shortener.network.circuit_breaker import (
    SharedBreaker,
    build_breaker,
    is_open,
    trip,
)

PREVIEW = {
    "title": "Example Domain",
    "description": "An example page",
    "favicon": "https://example.com/favicon.ico",
}


@pytest.fixture(name="breaker", autouse=True)
def fixture_breaker(monkeypatch: pytest.MonkeyPatch) -> pybreaker.CircuitBreaker:
    """A closed preview breaker in memory (no Redis server in tests), no retry waits."""
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    circuit = build_breaker("preview", fail_max=3)
    monkeypatch.setattr("shortener.clients.preview.breaker", circuit)
    return circuit


def _create(client: Client, **body: Any) -> ShortURL:
    """POST a new short URL; the saved row."""
    response = client.post(
        "/api/v1/urls/",
        {"original_url": "https://example.com/", **body},
        content_type="application/json",
    )
    assert response.status_code == 201
    return ShortURL.objects.get(short_code=response.json()["short_code"])


@pytest.mark.django_db
def test_preview_fills_empty_fields(
    auth_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No title sent → all three come from the preview."""
    monkeypatch.setattr(
        "shortener.services.short_codes.create.add_preview.fetch_preview",
        lambda url: PREVIEW,
    )
    url = _create(auth_client)
    assert (url.title, url.description, url.favicon) == tuple(PREVIEW.values())


@pytest.mark.django_db
def test_preview_keeps_the_users_title(
    auth_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A title the user sent wins over the preview's."""
    monkeypatch.setattr(
        "shortener.services.short_codes.create.add_preview.fetch_preview",
        lambda url: PREVIEW,
    )
    url = _create(auth_client, title="Mine")
    assert url.title == "Mine"
    assert url.description == "An example page"


@pytest.mark.django_db
def test_preview_down_still_creates(auth_client: Client) -> None:
    """No preview (the test default) → the URL is created without one."""
    url = _create(auth_client)
    assert url.title is None


def test_fetch_preview_calls_the_service(
    monkeypatch: pytest.MonkeyPatch, service_keys: tuple[str, str]
) -> None:
    """POSTs the URL with a service token for the preview and returns its JSON."""
    response = MagicMock()
    response.json.return_value = PREVIEW
    post = MagicMock(return_value=response)
    monkeypatch.setattr(httpx, "post", post)
    assert fetch_preview("https://example.com/") == PREVIEW
    post.assert_called_once_with(
        f"{django_settings.PREVIEW_SERVICE_URL}/api/v1/preview/",
        json={"url": "https://example.com/"},
        headers=ANY,
        timeout=5,
    )
    scheme, token = post.call_args.kwargs["headers"]["Authorization"].split()
    claims = jwt.decode(
        token, service_keys[1], algorithms=["RS256"], audience="preview"
    )
    assert (scheme, claims["iss"]) == ("Bearer", "main-app")


def test_missing_key_skips_the_preview(
    monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    """No private key configured → ``None``, no call, no crash."""
    settings.SERVICE_JWT_PRIVATE_KEY = ""
    post = MagicMock()
    monkeypatch.setattr(httpx, "post", post)
    assert fetch_preview("https://example.com/") is None
    post.assert_not_called()


def test_fetch_preview_failure_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """Service down → ``None``, never an exception."""

    def down(*_: Any, **__: Any) -> None:
        """The service can't be reached."""
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "post", down)
    assert fetch_preview("https://example.com/") is None


def test_open_circuit_skips_the_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """After 3 failures, the next call returns ``None`` without a request."""

    def down(*_: Any, **__: Any) -> None:
        """The service can't be reached."""
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "post", down)
    for _ in range(3):
        fetch_preview("https://example.com/")
    post = MagicMock()
    monkeypatch.setattr(httpx, "post", post)
    assert fetch_preview("https://example.com/") is None
    post.assert_not_called()


def test_error_status_keeps_circuit_closed(
    monkeypatch: pytest.MonkeyPatch, breaker: pybreaker.CircuitBreaker
) -> None:
    """A 4xx for one URL is not an outage: the circuit stays closed."""
    response = MagicMock()
    response.raise_for_status.side_effect = httpx.HTTPError("400")
    monkeypatch.setattr(httpx, "post", MagicMock(return_value=response))
    assert fetch_preview("https://example.com/") is None
    assert breaker.current_state == "closed"


def test_no_call_when_circuit_open(
    monkeypatch: pytest.MonkeyPatch, breaker: pybreaker.CircuitBreaker
) -> None:
    """Open circuit → no call to the service."""
    breaker.open()
    post = MagicMock()
    monkeypatch.setattr(httpx, "post", post)
    assert fetch_preview("https://example.com/") is None
    post.assert_not_called()


def _service_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """The preview service answers with ``PREVIEW``."""
    response = MagicMock()
    response.json.return_value = PREVIEW
    monkeypatch.setattr(httpx, "post", MagicMock(return_value=response))


def _shared_breaker(monkeypatch: pytest.MonkeyPatch, redis: Any) -> None:
    """Preview uses a real ``SharedBreaker``; ``redis`` stands in for the connection."""
    monkeypatch.setattr(
        "url_shortener.network.circuit_breaker.shared.get_redis_connection", redis
    )
    monkeypatch.setattr(
        "shortener.clients.preview.breaker", SharedBreaker("preview", fail_max=3)
    )


def test_redis_circuit_open_skips_the_breaker(monkeypatch: pytest.MonkeyPatch) -> None:
    """Redis known down → no Redis call; the service is asked directly."""
    trip()
    connect = MagicMock()
    _shared_breaker(monkeypatch, connect)
    _service_ok(monkeypatch)
    assert fetch_preview("https://example.com/") == PREVIEW
    connect.assert_not_called()


def test_redis_down_opens_redis_circuit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Redis fails on first use → Redis circuit opens; the preview still comes."""

    def redis_down(_alias: str) -> None:
        """Redis can't be reached."""
        raise RedisConnectionError("down")

    _shared_breaker(monkeypatch, redis_down)
    _service_ok(monkeypatch)
    assert fetch_preview("https://example.com/") == PREVIEW
    assert is_open()
