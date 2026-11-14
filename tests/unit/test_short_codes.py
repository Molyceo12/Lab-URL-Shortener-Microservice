"""Tests for the short code service."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import User
from shortener.models import ShortURL
from shortener.services import short_codes


@pytest.mark.django_db
def test_new_url_gets_the_code_of_its_id() -> None:
    """A 7-character Sqids code of the row's ID, so two rows never share one."""
    first = short_codes.create_short_url("https://example.com/a/long/path")
    second = short_codes.create_short_url("https://example.org/")
    assert first.short_code == short_codes.code_for(first.pk)
    assert (len(first.short_code), first.short_code.isalnum()) == (7, True)
    assert first.short_code != second.short_code
    saved = ShortURL.objects.get(short_code=first.short_code)
    assert str(saved) == f"{saved.short_code} -> https://example.com/a/long/path"


@pytest.mark.django_db
@pytest.mark.parametrize("has_owner", [False, True])
def test_known_url_returns_the_row_and_a_new_alias_replaces_the_old(
    has_owner: bool,
) -> None:
    """With or without an owner, the same long URL gives back the same row."""
    owner = (
        User.objects.create_user(email="ana@example.com", username="ana")
        if has_owner
        else None
    )
    first = short_codes.create_short_url("https://example.com/", owner=owner)
    again = short_codes.create_short_url(
        "https://example.com/", owner=owner, custom_alias="docs"
    )
    assert (again.pk, again.short_code) == (first.pk, first.short_code)
    assert ShortURL.objects.get().custom_alias == "docs"


@pytest.mark.django_db
def test_new_url_writes_twice_and_a_known_one_once() -> None:
    """New: insert, then set the code. Known: the insert fails, then a read."""

    def writes(url: str) -> int:
        with CaptureQueriesContext(connection) as queries:
            short_codes.create_short_url(url)
        return sum(
            query["sql"].lstrip().startswith(("INSERT", "UPDATE"))
            for query in queries.captured_queries
        )

    assert writes("https://example.com/") == 2
    assert writes("https://example.com/") == 1
