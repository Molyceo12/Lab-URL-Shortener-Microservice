"""``run_together``: threads outside a transaction, one by one inside."""

import threading

import pytest
from django.db import transaction

from shortener.models import Click
from shortener.services.analytics import url_analytics
from tests.helpers import make_url
from url_shortener.utils.concurrency import run_together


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
