"""Tests for ``POST /api/v1/preview/``."""

import pytest
from rest_framework.test import APIClient

from preview_app.utils.errors import BlockedURL, FetchFailed, NotHTML

PREVIEW = {"title": "T", "description": "D", "favicon": "https://a.io/favicon.ico"}


@pytest.fixture(name="client")
def fixture_client() -> APIClient:
    """An API client for the preview endpoint."""
    return APIClient()


def test_preview_returns_the_data(
    client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A valid URL → 200 with title, description and favicon."""
    monkeypatch.setattr("preview_app.views.fetch_preview", lambda url: PREVIEW)
    response = client.post("/api/v1/preview/", {"url": "https://a.io/"}, format="json")
    assert response.status_code == 200
    assert response.json() == PREVIEW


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

    monkeypatch.setattr("preview_app.views.fetch_preview", fail)
    response = client.post("/api/v1/preview/", {"url": "https://a.io/"}, format="json")
    assert response.status_code == code
