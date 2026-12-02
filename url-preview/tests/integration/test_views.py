"""Tests for ``POST /api/v1/preview/``."""

from unittest.mock import MagicMock

import pytest
from rest_framework.test import APIClient

from preview_app.exceptions import BlockedURL, FetchFailed, NotHTML
from tests.conftest import MakeToken

PREVIEW = {"title": "T", "description": "D", "favicon": "https://a.io/favicon.ico"}


@pytest.fixture(name="client")
def fixture_client(make_token: MakeToken) -> APIClient:
    """An API client calling as the main app, with a valid service token."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token()}")
    return client


def test_preview_returns_the_data(
    client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A valid URL → 200 with title, description and favicon."""
    monkeypatch.setattr("preview_app.views.preview.fetch_preview", lambda url: PREVIEW)
    response = client.post("/api/v1/preview/", {"url": "https://a.io/"}, format="json")
    assert response.status_code == 200
    assert response.json() == PREVIEW


def test_private_host_is_400_before_fetching(
    client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The serializer refuses a private host; the service is never called."""
    fetch = MagicMock()
    monkeypatch.setattr("preview_app.views.preview.fetch_preview", fetch)
    monkeypatch.setattr("preview_app.validations.url.resolve", lambda host: [host])
    response = client.post(
        "/api/v1/preview/", {"url": "http://127.0.0.1/"}, format="json"
    )
    assert response.status_code == 400
    fetch.assert_not_called()


@pytest.mark.parametrize("url", ["not a url", "ftp://a.io/file", ""])
def test_bad_url_is_400(client: APIClient, url: str) -> None:
    """Not a URL, or not http/https → 400 before any fetch."""
    response = client.post("/api/v1/preview/", {"url": url}, format="json")
    assert response.status_code == 400
    assert "url" in response.json()


@pytest.mark.parametrize(
    ("error", "code"), [(BlockedURL, 400), (NotHTML, 415), (FetchFailed, 502)]
)
def test_fetch_errors_have_their_codes(
    client: APIClient, monkeypatch: pytest.MonkeyPatch, error: type, code: int
) -> None:
    """Not HTML → 415; unreachable → 502, never 500."""

    def fail(url: str) -> None:
        """The service fails with ``error``."""
        raise error()

    monkeypatch.setattr("preview_app.views.preview.fetch_preview", fail)
    response = client.post("/api/v1/preview/", {"url": "https://a.io/"}, format="json")
    assert response.status_code == code
