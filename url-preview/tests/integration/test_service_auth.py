"""Only the main app, with a valid service JWT, may call the preview API."""

import time
from unittest.mock import MagicMock

import pytest
from rest_framework.test import APIClient

from tests.conftest import MakeToken

URL = "/api/v1/preview/"
BODY = {"url": "https://a.io/"}


@pytest.fixture(name="fetch")
def fixture_fetch(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """The fetch service, so no page is downloaded."""
    fetch = MagicMock(return_value={"title": "", "description": "", "favicon": ""})
    monkeypatch.setattr("preview_app.views.preview.fetch_preview", fetch)
    return fetch


def _post(token: str | None) -> int:
    """POST with this Bearer token (none if ``None``); the status code."""
    client = APIClient()
    if token is not None:
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return int(client.post(URL, BODY, format="json").status_code)


def test_valid_token_is_accepted(make_token: MakeToken, fetch: MagicMock) -> None:
    """Signed by the main app, for the preview, not expired → 200."""
    assert _post(make_token()) == 200
    fetch.assert_called_once()


def test_no_token_is_403(fetch: MagicMock) -> None:
    """No ``Authorization`` header → 403 and no fetch."""
    assert _post(None) == 403
    fetch.assert_not_called()


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "other-service"},
        {"iss": "someone-else"},
        {"exp": int(time.time()) - 1},
    ],
    ids=["wrong-audience", "wrong-issuer", "expired"],
)
def test_bad_claims_are_403(
    make_token: MakeToken, fetch: MagicMock, claims: dict[str, object]
) -> None:
    """Token for another service, from another issuer, or expired → 403."""
    assert _post(make_token(**claims)) == 403
    fetch.assert_not_called()


def test_untrusted_key_is_403(
    make_token: MakeToken, fetch: MagicMock, other_private_key: str
) -> None:
    """A well-formed token signed with another key → 403."""
    assert _post(make_token(private_key=other_private_key)) == 403
    fetch.assert_not_called()


def test_garbage_token_is_403(fetch: MagicMock) -> None:
    """Not a JWT at all → 403."""
    assert _post("not-a-jwt") == 403
    fetch.assert_not_called()
