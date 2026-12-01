"""Tests for the preview services: HTML parsing and fetching."""

from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from bs4 import BeautifulSoup

from preview_app.services import fetch_preview
from preview_app.services.parser import (
    extract_description,
    extract_favicon,
    extract_title,
)
from preview_app.utils.errors import FetchFailed, NotHTML

PAGE = b"""<html><head><meta charset="utf-8">
<title> Plain title </title>
<meta property="og:title" content=" OG title ">
<meta name="description" content="About the page">
<link rel="shortcut icon" href="/static/icon.png">
</head><body>caf\xc3\xa9</body></html>"""


def _soup(html: bytes | str) -> BeautifulSoup:
    """Parse ``html`` like the service does."""
    return BeautifulSoup(html, "html.parser")


def test_og_title_wins_over_title() -> None:
    """``og:title`` is preferred and stripped."""
    assert extract_title(_soup(PAGE)) == "OG title"


def test_title_tag_then_empty() -> None:
    """No ``og:title`` → ``<title>``; neither → empty."""
    assert extract_title(_soup("<title> Hi </title>")) == "Hi"
    assert extract_title(_soup("<p>no title</p>")) == ""


def test_description_falls_back_to_og() -> None:
    """``description`` first, then ``og:description``, then empty."""
    assert extract_description(_soup(PAGE)) == "About the page"
    og = '<meta property="og:description" content="From OG">'
    assert extract_description(_soup(og)) == "From OG"
    assert extract_description(_soup("<p></p>")) == ""


def test_favicon_is_absolute_with_default() -> None:
    """An icon link is joined to the page URL; none → ``/favicon.ico``."""
    assert extract_favicon(_soup(PAGE), "https://a.io/x/") == (
        "https://a.io/static/icon.png"
    )
    assert extract_favicon(_soup("<p></p>"), "https://a.io/x/") == (
        "https://a.io/favicon.ico"
    )


def _response(body: bytes, content_type: str, url: str = "https://a.io/") -> Any:
    """A streamed ``requests`` response with this body and type."""
    response = MagicMock()
    response.__enter__.return_value = response
    response.headers = {"Content-Type": content_type}
    response.raw.read.return_value = body
    response.url = url
    response.encoding = "ISO-8859-1"
    return response


def test_fetch_preview_reads_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTML without a charset header still decodes via ``<meta charset>``."""
    monkeypatch.setattr(requests, "get", lambda *a, **k: _response(PAGE, "text/html"))
    assert fetch_preview("https://a.io/") == {
        "title": "OG title",
        "description": "About the page",
        "favicon": "https://a.io/static/icon.png",
    }


def test_fetch_preview_refuses_non_html(monkeypatch: pytest.MonkeyPatch) -> None:
    """A PDF or image → ``NotHTML``."""
    response = _response(b"%PDF", "application/pdf")
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    with pytest.raises(NotHTML):
        fetch_preview("https://a.io/file.pdf")


def test_fetch_preview_passes_http_errors_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 404 from the site → ``FetchFailed``."""
    response = _response(b"", "text/html")
    response.raise_for_status.side_effect = requests.HTTPError("404")
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    with pytest.raises(FetchFailed):
        fetch_preview("https://a.io/missing")
