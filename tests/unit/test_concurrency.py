"""``run_together``: threads outside a transaction, one by one inside."""

import threading

import pytest
from django.db import transaction
from django.test import Client
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from accounts.services.tokens import revoke_access
from shortener.models import Click
from shortener.services.analytics import url_analytics
from shortener.services.cache import get_cached
from tests.helpers import make_url
from url_shortener.concurrency import run_together


def test_results_keep_the_order_and_use_other_threads() -> None:
    """Each function runs in a worker thread; results come back in call order."""
    main = threading.get_ident()
    results = run_together(lambda: ("a", threading.get_ident()), lambda: ("b", 0))
    assert [name for name, _ in results] == ["a", "b"]
    assert results[0][1] != main


@pytest.mark.django_db
def test_inside_a_transaction_it_runs_one_by_one() -> None:
    """Other threads can't see uncommitted rows, so it stays on this thread."""
    main = threading.get_ident()
    with transaction.atomic():
        assert run_together(threading.get_ident) == [main]


@pytest.mark.django_db(transaction=True)
def test_analytics_counts_in_threads() -> None:
    """Committed rows: the three counts run in threads and see the clicks."""
    url = make_url()
    Click.objects.create(url=url, country="Rwanda", referrer="https://a.io/")
    numbers = url_analytics(url)
    assert numbers.clicks_by_country == [{"country": "Rwanda", "total": 1}]
    assert numbers.top_referrers == [{"referrer": "https://a.io/", "total": 1}]
    assert [day["total"] for day in numbers.clicks_per_day] == [1]


@pytest.mark.django_db(transaction=True)
def test_duplicate_long_url_is_409_from_threads(auth_client: Client) -> None:
    """The alias and duplicate checks run in threads; a duplicate still gets 409."""
    make_url("abc1234", original_url="https://a.io/")
    make_url("xyz9876", original_url="https://b.io/")
    response = auth_client.patch(
        "/api/v1/urls/abc1234/",
        {"original_url": "https://b.io/"},
        content_type="application/json",
    )
    assert response.status_code == 409


@pytest.mark.django_db(transaction=True)
def test_redirect_miss_caches_and_records_the_click(client: Client) -> None:
    """On a miss, caching and queuing the click run in threads; both happen."""
    url = make_url()
    assert client.get("/abc1234/").status_code == 302
    assert get_cached("abc1234") == {"id": url.pk, "original_url": url.original_url}
    url.refresh_from_db()
    assert url.click_count == 1


@pytest.mark.django_db(transaction=True)
def test_login_check_and_user_lookup_in_threads(client: Client, me: User) -> None:
    """Live token → 200; once revoked → 401, even with the lookup in a thread."""
    token = AccessToken.for_user(me)
    client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    assert client.get("/api/v1/urls/").status_code == 200
    revoke_access(token)
    assert client.get("/api/v1/urls/").status_code == 401


@pytest.mark.django_db(transaction=True)
def test_page_count_and_rows_in_threads(auth_client: Client) -> None:
    """Count and rows come back together; a page past the end is still 404."""
    for number in range(3):
        make_url(f"code{number:03}")
    body = auth_client.get("/api/v1/urls/").json()
    assert body["count"] == 3
    assert len(body["results"]) == 3
    assert auth_client.get("/api/v1/urls/?page=2").status_code == 404
