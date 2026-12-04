"""``GET /<short_code>/`` served from the cache, and cleared on every change."""

import time
from typing import Any
from unittest.mock import MagicMock

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from kombu.exceptions import OperationalError

from shortener.cache import MISSING, get_cached
from shortener.models import ShortURL
from shortener.services.clicks.buffer import drain
from shortener.tasks import enqueue_click_task
from tests.helpers import make_url
from url_shortener.settings import base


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
    drain()
    assert get_cached(path.strip("/")) == {
        "id": url.pk,
        "original_url": url.original_url,
    }
    assert not _url_queries(client, path)
    drain()
    url.refresh_from_db()
    assert url.click_count == 2


@pytest.mark.django_db
def test_redis_down_still_redirects(
    client: Client,
    settings: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """First hanging redirect trips the breaker (~1 s); later ones skip Redis."""
    # A non-routable address hangs instead of refusing, like a stopped Redis host.
    dead = "redis://10.255.255.1:6379/0"
    settings.CACHES = {
        **settings.CACHES,
        "default": {**settings.CACHES["default"], **base.CACHES["default"]},
    }
    settings.CACHES["default"]["LOCATION"] = dead

    def broker_down(*_: Any, **__: Any) -> None:
        """RabbitMQ can't be reached either: the click is saved directly."""
        raise OperationalError("down")

    monkeypatch.setattr(enqueue_click_task, "apply_async", broker_down)
    make_url()
    first_start = time.monotonic()
    assert client.get("/abc1234/").status_code == 302
    assert time.monotonic() - first_start < 2.5
    url = ShortURL.objects.get(short_code="abc1234")
    assert url.click_count == 1

    second_start = time.monotonic()
    assert client.get("/abc1234/").status_code == 302
    assert time.monotonic() - second_start < 0.5


@pytest.mark.django_db
def test_switched_off_codes_are_not_cached(client: Client) -> None:
    """Switched off code → 404 and no key."""
    make_url(is_active=False)
    assert client.get("/abc1234/").status_code == 404
    assert get_cached("abc1234") is None


@pytest.mark.django_db
def test_unknown_code_is_cached_as_missing(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    """Unknown → 404 cached, repeat skips the database; creating it clears the key."""
    assert client.get("/abc1234/").status_code == 404
    assert get_cached("abc1234") == MISSING
    with CaptureQueriesContext(connection) as queries:
        assert client.get("/abc1234/").status_code == 404
    assert not queries.captured_queries
    with django_capture_on_commit_callbacks(execute=True):
        make_url()
    assert client.get("/abc1234/").status_code == 302


@pytest.mark.django_db
def test_save_clears_code_alias_and_old_alias(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    """New target and alias: old keys go; code → new target, old alias → 404."""
    url = make_url(custom_alias="docs")
    client.get("/abc1234/")
    client.get("/docs/")
    with django_capture_on_commit_callbacks(execute=True):
        url.original_url = "https://example.com/new/"
        url.custom_alias = "guide"
        url.save()
    assert get_cached("abc1234") is None
    assert get_cached("docs") is None
    assert client.get("/abc1234/")["Location"] == "https://example.com/new/"
    assert client.get("/docs/").status_code == 404


@pytest.mark.django_db
def test_saving_other_fields_keeps_the_cache(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    """A new title or description doesn't change the redirect: the key stays."""
    url = make_url()
    client.get("/abc1234/")
    with django_capture_on_commit_callbacks(execute=True):
        url.title = "New title"
        url.description = "New description"
        url.save()
    assert get_cached("abc1234") is not None


@pytest.mark.django_db
@pytest.mark.parametrize("delete", ["url", "owner"])
def test_delete_or_cascade_clears_the_cache(
    client: Client, django_capture_on_commit_callbacks: Any, delete: str
) -> None:
    """Deleting the URL, or its owner (cascade), drops the key: next visit 404."""
    url = make_url()
    client.get("/abc1234/")
    with django_capture_on_commit_callbacks(execute=True):
        (url if delete == "url" else url.owner).delete()
    assert get_cached("abc1234") is None
    assert client.get("/abc1234/").status_code == 404


@pytest.mark.django_db
def test_code_set_in_a_second_save_clears_missing(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    """Created without a code, then given one (as the API does) → missing key gone."""
    assert client.get("/abc1234/").status_code == 404
    with django_capture_on_commit_callbacks(execute=True):
        url = make_url("")
        url.short_code = "abc1234"
        url.save(update_fields=["short_code"])
    assert get_cached("abc1234") is None
    assert client.get("/abc1234/").status_code == 302


@pytest.mark.django_db
def test_change_queues_a_second_delete(
    django_capture_on_commit_callbacks: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a redirect change the keys are deleted again 5 s later (race cleanup)."""
    send = MagicMock()
    monkeypatch.setattr("shortener.signals.forget_again_task.apply_async", send)
    url = make_url(custom_alias="docs")
    with django_capture_on_commit_callbacks(execute=True):
        url.original_url = "https://example.com/new/"
        url.save()
    send.assert_called_once_with(("abc1234", "docs", "docs"), countdown=5, retry=False)
