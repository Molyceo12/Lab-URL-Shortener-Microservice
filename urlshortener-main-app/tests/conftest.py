"""Shared test fixtures."""

import importlib
import logging
from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.cache import cache, caches
from django.test import Client
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from tests.helpers import get_me
from url_shortener import celery_app
from url_shortener.network.circuit_breaker import reset
from url_shortener.settings import base


@pytest.fixture(autouse=True, scope="session")
def _no_log_file() -> None:
    """Tests mustn't write to logs/app.log; console and ``caplog`` still work."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(handler, logging.FileHandler):
            root.removeHandler(handler)
            handler.close()


@pytest.fixture(autouse=True, scope="session")
def _eager_celery() -> None:
    """Tasks run inside ``.delay()``: no Redis broker or worker in tests."""
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True


@pytest.fixture(autouse=True)
def _clear_cache(settings: Any) -> None:
    """Start each test with an empty in-memory cache.

    The real cache is Redis; tests run without a Redis server, and one test
    process has no workers to share counts with.
    """
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
        "throttle": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "throttle",
        },
    }
    cache.clear()
    caches["throttle"].clear()
    reset()


class FakeRedis:
    """Redis without a server: ``SET``/``EXISTS`` for tokens, lists for clicks."""

    def __init__(self) -> None:
        """No keys yet."""
        self.keys: dict[str, int] = {}
        self.lists: dict[str, list[bytes]] = {}

    def rpush(self, key: str, value: str) -> int:
        """Append to the list; its new length."""
        self.lists.setdefault(key, []).append(value.encode())
        return len(self.lists[key])

    def lpop(self, key: str, count: int) -> list[bytes] | None:
        """Take up to ``count`` from the front; ``None`` when empty, like Redis."""
        items = self.lists.get(key, [])
        popped, self.lists[key] = items[:count], items[count:]
        return popped or None

    def set(self, key: str, _value: int, ex: int) -> None:
        """Keep the key and its TTL."""
        self.keys[key] = ex

    def exists(self, key: str) -> int:
        """1 if the key is there, like Redis."""
        return int(key in self.keys)


@pytest.fixture(name="redis", autouse=True)
def fixture_redis(monkeypatch: pytest.MonkeyPatch) -> FakeRedis:
    """Every test talks to this instead of Redis."""
    fake = FakeRedis()
    monkeypatch.setattr(
        "accounts.services.tokens.get_redis_connection", lambda alias: fake
    )
    monkeypatch.setattr(
        "shortener.services.clicks.buffer.get_redis_connection", lambda alias: fake
    )
    return fake


@pytest.fixture(autouse=True)
def _no_preview_service(monkeypatch: pytest.MonkeyPatch) -> None:
    """No preview service in tests: creating a URL gets no preview."""
    monkeypatch.setattr(
        "shortener.services.short_codes.create.fetch_preview", lambda url: None
    )


@pytest.fixture(name="service_keys", scope="session")
def fixture_service_keys() -> tuple[str, str]:
    """A test RSA key pair for service JWTs: (private, public) PEM."""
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


@pytest.fixture(autouse=True)
def _service_key(settings: Any, service_keys: tuple[str, str]) -> None:
    """Service JWTs are signed with the test private key."""
    settings.SERVICE_JWT_PRIVATE_KEY = service_keys[0]


@pytest.fixture(name="me")
def fixture_me(db: None) -> User:  # pylint: disable=unused-argument
    """The logged-in user of ``auth_client``."""
    return get_me()


@pytest.fixture(name="premium")
def fixture_premium(me: User) -> User:
    """Make ``me`` a Premium user."""
    me.tier = User.Tier.PREMIUM
    me.save()
    return me


@pytest.fixture(name="auth_client")
def fixture_auth_client(client: Client, me: User) -> Client:
    """``client`` that sends ``me``'s access token on every request."""
    client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {AccessToken.for_user(me)}"
    return client


@pytest.fixture(name="reload_base")
def fixture_reload_base(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """Give the ``base`` settings module to reload with a fake environment.

    Afterwards the fake environment is undone and ``base`` reloaded, so later
    tests see the real values.
    """
    yield base
    monkeypatch.undo()
    importlib.reload(base)
