"""Tests for the URL API: create, list, one URL and its update."""

from datetime import timedelta
from typing import Any

import pytest
from django.db import IntegrityError, connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from shortener.models import Click, ShortURL, Tag
from shortener.utils.messages import ALIAS_TAKEN
from tests.helpers import expire, owner

pytestmark = pytest.mark.django_db

FUTURE = (timezone.now() + timedelta(days=7)).isoformat()
ONE_URL = "/api/v1/urls/abc1234/"


def _url(code: str = "abc1234", **fields: Any) -> ShortURL:
    """Save a short URL with the given code."""
    # Each code gets its own long URL: one owner keeps one row per long URL.
    fields.setdefault("original_url", f"https://example.com/{code}/")
    fields.setdefault("owner", owner())
    return ShortURL.objects.create(short_code=code, **fields)


@pytest.fixture(autouse=True)
def _login(client: Client) -> None:
    """Every call is made by ``me``, a Premium user (aliases are a paid feature)."""
    me = owner()
    me.tier = User.Tier.PREMIUM
    me.save()
    client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {AccessToken.for_user(me)}"


def _post(client: Client, **data: Any) -> Any:
    """POST JSON to ``/api/v1/urls/`` with the long URL of ``abc1234`` plus ``data``."""
    body = {"original_url": "https://example.com/abc1234/"}
    body.update(data)
    return client.post("/api/v1/urls/", body, content_type="application/json")


def url_code(body: dict[str, Any]) -> str:
    """The short code in a response body."""
    return str(body["short_code"])


def _send(client: Client, method: str, data: dict[str, Any]) -> Any:
    """PUT or PATCH JSON to ``abc1234``."""
    return getattr(client, method)(ONE_URL, data, content_type="application/json")


# --- create -------------------------------------------------------------


def test_create_with_alias_expiry_tags_and_details(client: Client) -> None:
    """Every optional field is saved; tags are trimmed, lowercased and reused."""
    Tag.objects.create(name="python")
    response = _post(
        client,
        custom_alias="docs",
        expires_at=FUTURE,
        title="Docs",
        tags=[" Python ", "web"],
    )
    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Short URL created.")
    assert body["short_url"] == f"http://testserver/{url_code(body)}/"
    assert body["tags"] == ["python", "web"]
    url = ShortURL.objects.get(custom_alias="docs")
    assert (url.title, url.expires_at is not None) == ("Docs", True)
    assert Tag.objects.filter(name="python").count() == 1


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"original_url": "not-a-url"}, "original_url"),
        ({"original_url": ""}, "original_url"),
        ({"original_url": "ftp://files.example.com/x"}, "original_url"),
        ({"original_url": "http://localhost:8000/"}, "original_url"),
        ({"original_url": "http://127.0.0.1/admin/"}, "original_url"),
        ({"original_url": "http://10.0.0.5/"}, "original_url"),
        ({"original_url": "http://localtest.me/"}, "original_url"),
        ({"original_url": "http://127.0.0.1.nip.io/"}, "original_url"),
        ({"original_url": "http://testserver/abc1234/"}, "original_url"),
        ({"custom_alias": "API"}, "custom_alias"),
        ({"custom_alias": "health"}, "custom_alias"),
        ({"custom_alias": "metrics"}, "custom_alias"),
        ({"custom_alias": "abc1234"}, "custom_alias"),
        ({"custom_alias": "has space"}, "custom_alias"),
        ({"expires_at": "2000-01-01T00:00:00Z"}, "expires_at"),
    ],
)
def test_bad_input_returns_400(
    client: Client, data: dict[str, str], field: str
) -> None:
    """Bad, non-web, local, private or own-host URL; reserved, 7-character or bad
    alias; past expiry."""
    response = _post(client, **data)
    assert response.status_code == 400
    assert field in response.json()
    assert not ShortURL.objects.exists()


@pytest.mark.parametrize("method", ["post", "patch"])
def test_taken_alias_returns_409(client: Client, method: str) -> None:
    """On create or update, an alias can't repeat another URL's alias."""
    _url("bbb2222", custom_alias="docs")
    if method == "post":
        response = _post(client, custom_alias="docs")
    else:
        _url()
        response = _send(client, "patch", {"custom_alias": "docs"})
    assert response.status_code == 409
    assert response.json()["detail"] == ALIAS_TAKEN


@pytest.mark.parametrize("case", ["new", "own", "patch"])
def test_alias_taken_at_the_same_moment_returns_409(
    client: Client, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Another request takes the alias after our check: 409, not a crash."""
    monkeypatch.setattr(
        "shortener.serializers.short_url.check_alias_free", lambda *args: None
    )
    _url("bbb2222", custom_alias="docs")
    if case == "new":
        response = _post(client, custom_alias="docs")
    elif case == "own":
        _url()
        response = _post(client, custom_alias="docs")
    else:
        _url()
        response = _send(client, "patch", {"custom_alias": "docs"})
    assert response.status_code == 409
    assert response.json()["detail"] == ALIAS_TAKEN


# --- one short URL per owner and long URL -------------------------------


@pytest.mark.parametrize(
    ("saved", "sent", "alias"),
    [
        ({}, {}, None),
        ({"is_active": False}, {}, None),
        ({"custom_alias": "docs"}, {}, "docs"),
        ({"custom_alias": "docs"}, {"custom_alias": "docs"}, "docs"),
        ({"custom_alias": "docs"}, {"custom_alias": "guide"}, "guide"),
    ],
)
def test_known_url_returns_the_same_row(
    client: Client, saved: dict[str, Any], sent: dict[str, str], alias: str | None
) -> None:
    """Same code, still one row, even inactive; a new alias replaces the old."""
    _url(**saved)
    response = _post(client, **sent)
    assert response.status_code == 200
    assert response.json()["message"] == (
        "You already had this URL; its details were updated."
    )
    assert response.json()["short_code"] == "abc1234"
    assert ShortURL.objects.get().custom_alias == alias


def test_resubmit_saves_the_details_sent(client: Client) -> None:
    """New title, expiry and tags are saved; is_active not sent stays as it was."""
    _url(title="Old", is_active=False)
    expiry = (timezone.now() + timedelta(days=3)).isoformat()
    response = _post(client, title="New", expires_at=expiry, tags=["docs"])
    assert response.status_code == 200
    url = ShortURL.objects.get()
    assert (url.title, url.is_active) == ("New", False)
    assert url.expires_at is not None
    assert [tag.name for tag in url.tags.all()] == ["docs"]


def test_rule_is_per_owner_and_the_database_enforces_it(client: Client) -> None:
    """Another owner gets a new row; the constraint stops a duplicate."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    _url(owner=user)
    assert _post(client).status_code == 201
    assert ShortURL.objects.count() == 2
    with pytest.raises(IntegrityError):
        _url("bbb2222", owner=user, original_url="https://example.com/abc1234/")


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_someone_elses_url_returns_403(client: Client, method: str) -> None:
    """Codes can be guessed, so reading another user's URL is refused too."""
    _url(owner=User.objects.create_user(email="ana@example.com", username="ana"))
    response = _send(client, method, {"title": "Mine now"})
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only access your own short URLs."
    assert ShortURL.objects.get().title != "Mine now"


def test_patch_to_a_long_url_the_owner_has_returns_409(client: Client) -> None:
    """Changing to a long URL already saved would make a second row for it."""
    _url("bbb2222", original_url="https://other.com/")
    _url()
    response = _send(client, "patch", {"original_url": "https://other.com/"})
    assert response.status_code == 409


# --- list ---------------------------------------------------------------


def test_list_shows_only_my_urls(client: Client) -> None:
    """Only the logged-in user's URLs; ``?status=`` and ``?ordering=`` filter them."""
    bob = User.objects.create_user(email="bob@example.com", username="bob")
    _url("live111", click_count=1)
    _url("hot1111", click_count=9)
    _url("off1111", is_active=False)
    expire(_url("old1111", expires_at=timezone.now() + timedelta(seconds=1)))
    _url("bob1111", owner=bob)

    def codes(query: str = "") -> list[str]:
        url = f"/api/v1/urls/?{query}"
        results = client.get(url).json()["results"]
        return [item["short_code"] for item in results]

    assert set(codes()) == {"live111", "hot1111", "off1111", "old1111"}
    assert set(codes("status=active")) == {"live111", "hot1111"}
    assert codes("status=expired") == ["old1111"]
    assert codes("status=active&ordering=popular") == ["hot1111", "live111"]


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ("status=old", "Use active or expired."),
        ("ordering=newest", "Use popular."),
    ],
)
def test_unknown_filter_returns_400(client: Client, query: str, message: str) -> None:
    """The list needs a user id; only documented filter values; error = toast."""
    response = client.get(f"/api/v1/urls/?{query}")
    errors = response.json()
    assert (response.status_code, next(iter(errors.values()))) == (400, [message])


# --- detail and update --------------------------------------------------


def test_detail_shows_click_totals(client: Client) -> None:
    """Per-country totals (most first; ``""`` = unknown); no second click count."""
    url = _url()
    for country in ["Ghana", "Rwanda", "Rwanda", ""]:
        Click.objects.create(url=url, country=country)
    detail = client.get(ONE_URL).json()
    assert "total_clicks" not in detail
    assert detail["clicks_by_country"] == [
        {"country": "Rwanda", "total": 2},
        {"country": "", "total": 1},
        {"country": "Ghana", "total": 1},
    ]


@pytest.mark.parametrize("route", ["list", "detail"])
def test_query_count_does_not_grow(client: Client, route: str) -> None:
    """List: owners and tags load together. Detail: clicks are one GROUP BY."""
    tag = Tag.objects.create(name="docs")
    _url().tags.add(tag)
    route = "/api/v1/urls/" if route == "list" else ONE_URL

    def queries() -> int:
        with CaptureQueriesContext(connection) as context:
            client.get(route)
        return len(context)

    before = queries()
    for number in range(1, 5):
        _url(f"url000{number}").tags.add(tag)
        Click.objects.create(url=ShortURL.objects.get(short_code="abc1234"))
    assert queries() == before


def test_update_keeps_or_replaces_tags_and_clears_the_alias(client: Client) -> None:
    """PATCH keeps unsent tags; PUT replaces them; ``null`` clears the alias."""
    _url(custom_alias="docs").tags.add(Tag.objects.create(name="keep"))
    patched = _send(client, "patch", {"custom_alias": "docs", "title": "T"})
    assert patched.json()["tags"] == ["keep"]
    put = _send(
        client,
        "put",
        {
            "original_url": "https://example.com/new",
            "is_active": False,
            "tags": ["new"],
        },
    )
    assert put.json()["tags"] == ["new"]
    _send(client, "patch", {"custom_alias": None})
    url = ShortURL.objects.get()
    assert (url.original_url, url.is_active, url.custom_alias) == (
        "https://example.com/new",
        False,
        None,
    )


def test_message_comes_first_and_list_items_have_none(client: Client) -> None:
    """One URL: ``message`` is the first field. A list: one message for the page."""
    _url()
    one = client.get(ONE_URL).json()
    assert next(iter(one)) == "message"
    assert one["message"] == "Short URL loaded."
    page = client.get("/api/v1/urls/").json()
    assert next(iter(page)) == "message"
    assert page["message"] == "Short URLs loaded."
    assert "message" not in page["results"][0]
