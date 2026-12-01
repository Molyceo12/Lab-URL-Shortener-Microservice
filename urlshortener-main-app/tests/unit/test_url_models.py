"""Tests for ``ShortURL``, ``Tag``, ``Click`` and the ``ShortURL`` queries."""

from datetime import timedelta
from importlib import import_module

import pytest
from django.apps import apps
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from shortener.models import ShortURL, Tag
from tests.helpers import expire, owner

pytestmark = pytest.mark.django_db


def _url(code: str = "abc1234", **fields: object) -> ShortURL:
    """Save a short URL with the given code."""
    # Each code gets its own long URL: one owner keeps one row per long URL.
    fields.setdefault("original_url", f"https://example.com/{code}/")
    fields.setdefault("owner", owner())
    return ShortURL.objects.create(short_code=code, **fields)


def test_database_rules() -> None:
    """Many ``None`` aliases but no repeated alias; no past expiry; tags are
    saved lowercase and trimmed, so ``PYTHON`` clashes with ``" Python "``."""
    _url("aaa1111")
    _url("bbb2222")
    _url("ccc3333", custom_alias="docs")
    assert Tag.objects.create(name=" Python ").name == "python"
    for broken in (
        lambda: _url("ddd4444", custom_alias="docs"),
        lambda: _url("eee5555", expires_at=timezone.now() - timedelta(days=1)),
        lambda: Tag.objects.create(name="PYTHON"),
    ):
        with transaction.atomic(), pytest.raises(IntegrityError):
            broken()


def test_active_and_expired_urls() -> None:
    """Active skips switched-off and expired URLs; expired returns only expired."""
    live = _url("live111")
    _url("off1111", is_active=False)
    old = _url("old1111", expires_at=timezone.now() + timedelta(seconds=1))
    expire(old)
    assert list(ShortURL.objects.active_urls()) == [live]
    assert list(ShortURL.objects.expired_urls()) == [old]


def test_popular_urls_most_clicked_first_and_chainable() -> None:
    """Ordered by ``click_count``; chaining a filter keeps working."""
    user = User.objects.create_user(email="ana@example.com", username="ana")
    low = _url("low1111", click_count=1, owner=user)
    high = _url(
        "high111", click_count=9, owner=user, original_url="https://example.com/high"
    )
    _url("other11", click_count=50)
    popular = ShortURL.objects.popular_urls().filter(owner=user)
    assert list(popular) == [high, low]


def test_default_tags_migration_and_its_undo() -> None:
    """``0003`` seeds ``marketing`` and ``social``; undo removes only those."""
    assert {"marketing", "social"} <= set(Tag.objects.values_list("name", flat=True))
    migration = import_module("shortener.migrations.0003_seed_default_tags")
    Tag.objects.create(name="docs")
    migration.remove_tags(apps, None)
    assert list(Tag.objects.values_list("name", flat=True)) == ["docs"]
    migration.add_tags(apps, None)
    assert Tag.objects.count() == 3


@pytest.mark.django_db
def test_tag_name_is_unique_in_any_case_without_save() -> None:
    """The database refuses ``Docs`` when ``docs`` exists, even in a bulk insert."""
    Tag.objects.create(name="docs")
    with pytest.raises(IntegrityError):
        Tag.objects.bulk_create([Tag(name="Docs")])
