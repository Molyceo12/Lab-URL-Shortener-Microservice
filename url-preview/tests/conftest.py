"""Shared test fixtures."""

import time
from collections.abc import Callable
from typing import Any

import jwt
import pybreaker
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings as django_settings

from preview_app.exceptions import is_transient
from short_url_preview.network import circuit_breaker as breaker

MakeToken = Callable[..., str]


def _pem_pair() -> tuple[str, str]:
    """A new RSA key pair as PEM: (private, public)."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private.decode(), public.decode()


@pytest.fixture(name="keys", scope="session")
def fixture_keys() -> tuple[str, str]:
    """The main app's key pair for this test run."""
    return _pem_pair()


@pytest.fixture(autouse=True)
def _trust_test_key(settings: Any, keys: tuple[str, str]) -> None:
    """The preview trusts the test public key."""
    settings.SERVICE_JWT_PUBLIC_KEY = keys[1]


@pytest.fixture(name="make_token")
def fixture_make_token(keys: tuple[str, str]) -> MakeToken:
    """Sign a token like the main app; keyword args override claims or the key."""

    def make(private_key: str | None = None, **claims: Any) -> str:
        """A valid token unless ``claims`` or ``private_key`` say otherwise."""
        now = int(time.time())
        payload = {"iss": "main-app", "aud": "preview", "iat": now, "exp": now + 60}
        payload.update(claims)
        return jwt.encode(payload, private_key or keys[0], algorithm="RS256")

    return make


@pytest.fixture(name="other_private_key", scope="session")
def fixture_other_private_key() -> str:
    """A private key the preview doesn't trust."""
    return _pem_pair()[0]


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
                fail_max=django_settings.BREAKER_FAIL_MAX,
                reset_timeout=django_settings.BREAKER_COOLDOWN,
                exclude=[lambda exc: not is_transient(exc)],
            ),
        )

    monkeypatch.setattr(breaker, "domain_breaker", in_memory)
    monkeypatch.setattr(breaker.redis_client, "ping", lambda: True)
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda _: None)
    breaker.redis_breaker.close()
    return breakers
