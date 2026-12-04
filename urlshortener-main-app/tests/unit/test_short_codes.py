"""Tests for the short code service."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from shortener.services import short_codes
from tests.helpers import owner


@pytest.mark.django_db
def test_new_url_gets_a_random_code() -> None:
    """7 random letters and digits, unrelated to the row's ID."""
    first = short_codes.create_short_url(
        "https://example.com/a/long/path", owner=owner()
    )
    second = short_codes.create_short_url("https://example.org/", owner=owner())
    assert first.short_code is not None
    assert (len(first.short_code), first.short_code.isalnum()) == (7, True)
    assert first.short_code != second.short_code


@pytest.mark.django_db
def test_a_taken_code_is_drawn_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first draw clashes with an existing code; the second is used."""
    taken = short_codes.create_short_url("https://example.com/", owner=owner())
    draws = iter([taken.short_code, "Zz9Yy8X"])
    monkeypatch.setattr(
        "shortener.services.short_codes.codes.new_code", lambda: next(draws)
    )
    url = short_codes.create_short_url("https://example.org/", owner=owner())
    assert url.short_code == "Zz9Yy8X"


@pytest.mark.django_db
def test_new_url_writes_twice_and_a_known_one_once() -> None:
    """New: insert, then set the code. Known: the insert fails, then a read."""

    def writes(url: str) -> int:
        with CaptureQueriesContext(connection) as queries:
            short_codes.create_short_url(url, owner=user)
        return sum(
            query["sql"].lstrip().startswith(("INSERT", "UPDATE"))
            for query in queries.captured_queries
        )

    user = owner()
    assert writes("https://example.com/") == 2
    assert writes("https://example.com/") == 1
