"""``GET /health/``: database and Redis status."""

import pytest
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError

from url_shortener.services.health import check_database, check_redis


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("database", "redis", "status"),
    [(True, True, 200), (False, True, 503), (True, False, 503)],
)
def test_health_reports_each_check(
    client: Client,
    monkeypatch: pytest.MonkeyPatch,
    database: bool,
    redis: bool,
    status: int,
) -> None:
    """Both up → 200; either down → 503 naming it. Public: no token needed."""
    monkeypatch.setattr(
        "url_shortener.services.health.check_database", lambda: database
    )
    monkeypatch.setattr("url_shortener.services.health.check_redis", lambda: redis)
    response = client.get("/health/")
    assert response.status_code == status
    assert response.json() == {
        "database": "ok" if database else "down",
        "redis": "ok" if redis else "down",
    }


@pytest.mark.django_db
def test_database_check_runs_a_real_query() -> None:
    """The test database answers ``SELECT 1``."""
    assert check_database() is True


def test_redis_check_is_false_when_redis_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Redis error means down, not a crash."""

    def unreachable(alias: str) -> None:
        raise RedisConnectionError(alias)

    monkeypatch.setattr(
        "url_shortener.services.health.get_redis_connection", unreachable
    )
    assert check_redis() is False
