"""Tests for creating with details, listing, and one URL's get / update / delete."""

from datetime import timedelta
from typing import Any

import pytest
from django.db import IntegrityError, connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import User
from shortener.models import Click, ShortURL, Tag
from tests.helpers import expire, owner

pytestmark = pytest.mark.django_db

FUTURE = (timezone.now() + timedelta(days=7)).isoformat()


def _url(code: str = "abc1234", **fields: Any) -> ShortURL:
    """Save a short URL with the given code."""
    # Each code gets its own long URL: one owner keeps one row per long URL.
    fields.setdefault("original_url", f"https://example.com/{code}/")
    fields.setdefault("owner", owner())
    return ShortURL.objects.create(short_code=code, **fields)


def _post(client: Client, **data: Any) -> Any:
    """POST JSON to ``/api/v1/urls/`` with a valid URL plus ``data``."""
    body = {"original_url": "https://example.com/abc1234/", "owner": owner().pk, **data}
    return client.post("/api/v1/urls/", body, content_type="application/json")


# --- create -------------------------------------------------------------


def test_create_with_alias_expiry_tags_and_details(client: Client) -> None:
    """Every optional field is saved; tags are trimmed, lowercased and reused."""
    Tag.objects.create(name="python")
    response = _post(
        client,
        custom_alias="docs",
        expires_at=FUTURE,
        title="Docs",
        description="Django docs",
        tags=[" Python ", "web"],
    )
    assert response.status_code == 201
    url = ShortURL.objects.get(custom_alias="docs")
    assert (url.title, url.description, url.expires_at is not None) == (
        "Docs",
        "Django docs",
        True,
    )
    assert response.json()["detail"]["tags"] == ["python", "web"]
    assert Tag.objects.filter(name="python").count() == 1


def test_client_cannot_set_read_only_fields(client: Client) -> None:
    """``short_code`` and ``click_count`` are ignored on input."""
    response = _post(client, short_code="mine", click_count=9)
    detail = response.json()["detail"]
    assert (detail["owner"], detail["click_count"]) == (owner().pk, 0)
    assert detail["short_code"] != "mine"


def test_create_with_an_owner_id_saves_the_owner(client: Client) -> None:
    """The id from register or login makes the user the owner."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    response = _post(client, owner=user.pk)
    assert response.status_code == 201
    assert response.json()["detail"]["owner"] == user.pk
    assert ShortURL.objects.get().owner == user


@pytest.mark.parametrize("sent", [999, None])
def test_unknown_or_missing_owner_returns_400(client: Client, sent: int | None) -> None:
    """Every short URL needs an owner who is a saved user."""
    response = _post(client, owner=sent)
    assert response.status_code == 400
    assert "owner" in response.json()["detail"]
    assert not ShortURL.objects.exists()


def test_patch_cannot_change_the_owner(client: Client) -> None:
    """The owner is set once, on create."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    _url()
    client.patch(
        "/api/v1/urls/abc1234/", {"owner": user.pk}, content_type="application/json"
    )
    assert ShortURL.objects.get().owner == owner()


@pytest.mark.parametrize(("method", "taken"), [("post", "docs"), ("patch", "docs")])
def test_taken_alias_returns_409(client: Client, method: str, taken: str) -> None:
    """On create or update, an alias can't repeat another alias or short code."""
    _url(custom_alias="docs")
    if method == "post":
        response = _post(client, original_url="https://other.com/", custom_alias=taken)
    else:
        _url("bbb2222")
        response = client.patch(
            "/api/v1/urls/bbb2222/",
            {"custom_alias": taken},
            content_type="application/json",
        )
    assert response.status_code == 409
    assert response.json() == {
        "status_code": 409,
        "message": "This alias is already taken.",
        "detail": "This alias is already taken.",
    }


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"custom_alias": "admin"}, "custom_alias"),
        ({"custom_alias": "API"}, "custom_alias"),
        ({"custom_alias": "abc1234"}, "custom_alias"),
        ({"custom_alias": "has space"}, "custom_alias"),
        ({"expires_at": "2000-01-01T00:00:00Z"}, "expires_at"),
    ],
)
def test_bad_alias_or_past_expiry_returns_400(
    client: Client, data: dict[str, str], field: str
) -> None:
    """Reserved or badly formed alias, or an expiry in the past → 400."""
    response = _post(client, **data)
    assert response.status_code == 400
    assert field in response.json()["detail"]
    assert not ShortURL.objects.exists()


# --- one short URL per owner and long URL -------------------------------


def test_same_url_twice_returns_the_same_row(client: Client) -> None:
    """Both answer 201 with the same code; still one row."""
    first = _post(client)
    again = _post(client)
    assert (first.status_code, again.status_code) == (201, 201)
    assert again.json()["detail"]["short_code"] == first.json()["detail"]["short_code"]
    assert ShortURL.objects.count() == 1


@pytest.mark.parametrize("state", ["inactive", "expired"])
def test_inactive_or_expired_row_is_returned_not_recreated(
    client: Client, state: str
) -> None:
    """The old row comes back as it is."""
    url = _url(is_active=state != "inactive")
    if state == "expired":
        expire(url)
    response = _post(client)
    assert response.status_code == 201
    assert response.json()["detail"]["short_code"] == "abc1234"
    assert ShortURL.objects.count() == 1


@pytest.mark.parametrize(("sent", "alias"), [(None, "docs"), ("docs", "docs")])
def test_no_or_same_alias_keeps_the_old_alias(
    client: Client, sent: str | None, alias: str
) -> None:
    """No alias, or the same one, returns the row with its alias."""
    _url(custom_alias="docs")
    response = _post(client, **({"custom_alias": sent} if sent else {}))
    assert response.status_code == 201
    assert response.json()["detail"]["custom_alias"] == alias


def test_new_alias_replaces_the_old_one_on_the_same_row(client: Client) -> None:
    """A different alias changes the row; no second row."""
    _url(custom_alias="docs")
    response = _post(client, custom_alias="guide")
    assert response.status_code == 201
    assert ShortURL.objects.get().custom_alias == "guide"


def test_another_owner_gets_their_own_row(client: Client) -> None:
    """The rule is per owner: one user's row doesn't block another user."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    _url(owner=user)
    response = _post(client)
    assert response.status_code == 201
    assert ShortURL.objects.count() == 2


def test_patch_to_a_long_url_the_owner_has_returns_409(client: Client) -> None:
    """Changing to a long URL already saved would make a second row for it."""
    _url()
    _url("bbb2222", original_url="https://other.com/")
    response = client.patch(
        "/api/v1/urls/bbb2222/",
        {"original_url": "https://example.com/abc1234/"},
        content_type="application/json",
    )
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "You already have a short URL for this long URL."
    )


def test_database_refuses_a_duplicate_for_one_owner() -> None:
    """The constraint stops a second row even when the API checks are skipped."""
    _url()
    with pytest.raises(IntegrityError):
        _url("bbb2222", original_url="https://example.com/abc1234/")


# --- list ---------------------------------------------------------------


def test_list_is_paginated(client: Client) -> None:
    """The list has its toast, ``count`` and ``results``; newest first."""
    _url("aaa1111")
    _url("bbb2222")
    response = client.get("/api/v1/urls/").json()
    assert response["message"] == "Short URLs loaded."
    body = response["detail"]
    assert body["count"] == 2
    assert [item["short_code"] for item in body["results"]] == ["bbb2222", "aaa1111"]


def test_list_filters_and_ordering(client: Client) -> None:
    """``?status=`` and ``?ordering=`` use the branch 6 queries."""
    _url("live111", click_count=1)
    _url("hot1111", click_count=9)
    _url("off1111", is_active=False)
    old = _url("old1111", expires_at=timezone.now() + timedelta(seconds=1))
    expire(old)

    def codes(query: str) -> list[str]:
        results = client.get(f"/api/v1/urls/?{query}").json()["detail"]["results"]
        return [item["short_code"] for item in results]

    assert set(codes("status=active")) == {"live111", "hot1111"}
    assert codes("status=expired") == ["old1111"]
    assert codes("status=active&ordering=popular") == ["hot1111", "live111"]


@pytest.mark.parametrize(
    ("query", "message"),
    [("status=old", "Use active or expired."), ("ordering=newest", "Use popular.")],
)
def test_unknown_filter_returns_400(client: Client, query: str, message: str) -> None:
    """Only the documented values are accepted; the error is the toast."""
    response = client.get(f"/api/v1/urls/?{query}")
    assert (response.status_code, response.json()["message"]) == (400, message)


def test_list_query_count_does_not_grow(client: Client) -> None:
    """Owners and tags are loaded together, so 5 URLs cost what 1 does."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    tag = Tag.objects.create(name="docs")

    def queries_for_list() -> int:
        with CaptureQueriesContext(connection) as queries:
            client.get("/api/v1/urls/")
        return len(queries)

    _url("url0000", owner=user).tags.add(tag)
    one = queries_for_list()
    for number in range(1, 5):
        _url(
            f"url000{number}", owner=user, original_url=f"https://example.com/{number}"
        ).tags.add(tag)
    assert queries_for_list() == one


# --- detail, update, delete ---------------------------------------------


@pytest.mark.parametrize(
    ("countries", "by_country"),
    [
        ([], []),
        (
            ["Ghana", "Rwanda", "Rwanda", ""],
            [
                {"country": "Rwanda", "total": 2},
                {"country": "", "total": 1},
                {"country": "Ghana", "total": 1},
            ],
        ),
    ],
)
def test_detail_shows_click_totals(
    client: Client, countries: list[str], by_country: list[dict[str, Any]]
) -> None:
    """``total_clicks`` and per-country totals (most first; ``""`` = unknown)."""
    url = _url()
    for country in countries:
        Click.objects.create(url=url, country=country)
    response = client.get("/api/v1/urls/abc1234/")
    detail = response.json()["detail"]
    assert (response.status_code, detail["total_clicks"]) == (200, len(countries))
    assert detail["clicks_by_country"] == by_country


def test_detail_query_count_does_not_grow_with_clicks(client: Client) -> None:
    """The country totals are one ``GROUP BY`` query, not one per click."""
    url = _url()

    def queries() -> int:
        with CaptureQueriesContext(connection) as context:
            client.get("/api/v1/urls/abc1234/")
        return len(context)

    Click.objects.create(url=url, country="Ghana")
    before = queries()
    for country in ["Kenya", "Rwanda", "Rwanda"]:
        Click.objects.create(url=url, country=country)
    assert queries() == before


def test_put_replaces_fields_and_tags(client: Client) -> None:
    """``PUT`` changes the URL, details and tags."""
    _url().tags.add(Tag.objects.create(name="old"))
    body = {
        "original_url": "https://example.com/new",
        "title": "New",
        "is_active": False,
        "tags": ["new"],
    }
    response = client.put(
        "/api/v1/urls/abc1234/", body, content_type="application/json"
    )
    assert response.status_code == 200
    detail = response.json()["detail"]
    assert (detail["title"], detail["tags"]) == ("New", ["new"])
    url = ShortURL.objects.get(short_code="abc1234")
    assert (url.original_url, url.is_active) == ("https://example.com/new", False)


def test_patch_keeps_own_alias_and_tags_and_null_clears_it(client: Client) -> None:
    """Own alias again is no clash; tags stay when not sent; ``null`` clears it."""
    _url(custom_alias="docs").tags.add(Tag.objects.create(name="keep"))
    response = client.patch(
        "/api/v1/urls/abc1234/",
        {"custom_alias": "docs", "title": "T"},
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()["detail"]["tags"] == ["keep"]
    response = client.patch(
        "/api/v1/urls/abc1234/", {"custom_alias": None}, content_type="application/json"
    )
    assert response.status_code == 200
    assert ShortURL.objects.get().custom_alias is None


def test_delete_returns_204_with_no_body(client: Client) -> None:
    """The URL is gone afterwards."""
    _url()
    response = client.delete("/api/v1/urls/abc1234/")
    assert response.status_code == 204
    assert response.content == b""
    assert not ShortURL.objects.exists()


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_unknown_code_returns_404(client: Client, method: str) -> None:
    """Every detail method answers 404 for a code that doesn't exist."""
    response = getattr(client, method)(
        "/api/v1/urls/nothing/", {}, content_type="application/json"
    )
    assert response.status_code == 404


def test_old_unversioned_route_is_gone(client: Client) -> None:
    """``/api/urls/`` moved to ``/api/v1/urls/``."""
    assert client.get("/api/urls/").status_code == 404
