"""``GET /<short_code>/`` served from the cache."""

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from shortener.services.cache import get_cached
from tests.helpers import make_url


def _url_queries(client: Client, path: str) -> list[str]:
    """Follow ``path``; the SQL that read the ``shortener_shorturl`` table."""
    with CaptureQueriesContext(connection) as queries:
        assert client.get(path).status_code == 302
    return [
        q["sql"]
        for q in queries.captured_queries
        if q["sql"].startswith("SELECT") and "shortener_shorturl" in q["sql"]
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/abc1234/", "/docs/"])
def test_first_visit_fills_the_cache_second_skips_the_database(
    client: Client, path: str
) -> None:
    """Miss → one URL lookup, then cached; hit → no lookup, click still saved."""
    url = make_url(custom_alias="docs")
    assert len(_url_queries(client, path)) == 1
    assert get_cached(path.strip("/")) == {
        "id": url.pk,
        "original_url": url.original_url,
    }
    assert not _url_queries(client, path)
    url.refresh_from_db()
    assert url.click_count == 2


@pytest.mark.django_db
def test_refused_codes_are_not_cached(client: Client) -> None:
    """Unknown and switched off codes → 404 and no key."""
    make_url(is_active=False)
    assert client.get("/abc1234/").status_code == 404
    assert client.get("/nope123/").status_code == 404
    assert get_cached("abc1234") is None
    assert get_cached("nope123") is None
