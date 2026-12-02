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
from preview_app.utils.errors import BlockedURL, FetchFailed, NotHTML

PAGE = b"""<html><head><meta charset="utf-8">
<title> Plain title </title>
<meta property="og:title" content=" OG title ">
<meta name="description" content="About the page">
<link rel="shortcut icon" href="/static/icon.png">
</head><body>caf\xc3\xa9</body></html>"""


# Fake DNS: test hosts resolve here instead of over the network.
DNS = {"a.io": "93.184.216.34", "internal.example": "10.0.0.5", "web": "172.20.0.13"}


@pytest.fixture(autouse=True)
def _fake_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """``resolve`` answers from ``DNS``; IP literals resolve to themselves."""
    monkeypatch.setattr(
        "preview_app.services.public_host.resolve",
        lambda host: [DNS.get(host, host)],
    )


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
    response.is_redirect = False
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


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://10.0.0.5/admin",
        "http://internal.example/",
        "http://web:8000/api/v1/urls/",
        "http://[::1]/",
    ],
)
def test_private_hosts_are_blocked(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Loopback, private, and names that resolve to them → ``BlockedURL``, no fetch."""
    monkeypatch.setitem(DNS, "localhost", "127.0.0.1")
    get = MagicMock()
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(BlockedURL):
        fetch_preview(url)
    get.assert_not_called()


def _redirect(location: str) -> Any:
    """A 302 response to ``location``."""
    response = _response(b"", "text/html")
    response.is_redirect = True
    response.headers = {"Location": location}
    return response


def test_redirect_to_a_private_host_is_blocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A public page redirecting to ``10.0.0.5`` → ``BlockedURL`` before that hop."""
    calls: list[str] = []

    def get(url: str, **_: Any) -> Any:
        """The first hop redirects inside the network."""
        calls.append(url)
        return _redirect("http://10.0.0.5/secret")

    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(BlockedURL):
        fetch_preview("https://a.io/")
    assert calls == ["https://a.io/"]


def test_public_redirect_is_followed(monkeypatch: pytest.MonkeyPatch) -> None:
    """A redirect to another public page is followed; the favicon uses the final URL."""
    hops = iter([_redirect("/home/"), _response(PAGE, "text/html")])
    monkeypatch.setattr(requests, "get", lambda *a, **k: next(hops))
    assert fetch_preview("https://a.io/")["favicon"] == "https://a.io/static/icon.png"


def test_redirect_loop_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """More than 5 redirects → ``FetchFailed``."""
    monkeypatch.setattr(requests, "get", lambda *a, **k: _redirect("/again"))
    with pytest.raises(FetchFailed):
        fetch_preview("https://a.io/")
