"""Shared test fixtures."""

import pybreaker
import pytest
from django.conf import settings

from preview_app.exceptions import is_transient
from short_url_preview.network import circuit_breaker as breaker


@pytest.fixture(autouse=True)
def _public_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """No real DNS in tests: every host resolves to a public address."""
    monkeypatch.setattr(
        "preview_app.validations.url.resolve", lambda host: ["93.184.216.34"]
    )


@pytest.fixture(name="domain_breakers", autouse=True)
def fixture_domain_breakers(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, pybreaker.CircuitBreaker]:
    """No Redis server in tests: Redis is "up" and domain breakers live in memory."""
    breakers: dict[str, pybreaker.CircuitBreaker] = {}

    def in_memory(host: str) -> pybreaker.CircuitBreaker:
        """Same rules as the real breaker, state in this dict."""
        return breakers.setdefault(
            host,
            pybreaker.CircuitBreaker(
                fail_max=settings.BREAKER_FAIL_MAX,
                reset_timeout=settings.BREAKER_COOLDOWN,
                exclude=[lambda exc: not is_transient(exc)],
            ),
        )

    monkeypatch.setattr(breaker, "domain_breaker", in_memory)
    monkeypatch.setattr(breaker.redis_client, "ping", lambda: True)
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    breaker.redis_breaker.close()
    return breakers
