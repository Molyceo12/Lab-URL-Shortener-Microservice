"""Tests for the internal service URLs."""

from typing import Any

from url_shortener.network.services import PREVIEW_METADATA_PATH, service_url


def test_preview_url_comes_from_settings(settings: Any) -> None:
    """The base URL is read from settings, so ``.env`` can change host or port."""
    settings.PREVIEW_SERVICE_URL = "http://preview-2:9000/"
    assert service_url("preview", PREVIEW_METADATA_PATH) == (
        "http://preview-2:9000/api/v1/preview/"
    )
