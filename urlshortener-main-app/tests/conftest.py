"""Shared test fixtures."""

import importlib
import ipaddress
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
from shortener.services.clicks.buffer import QUEUE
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
    """Tasks run inside ``.delay()``; the click queue is in memory, no RabbitMQ."""
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    celery_app.conf.broker_url = "memory://"


@pytest.fixture(autouse=True)
def _empty_click_queue() -> Iterator[None]:
    """Each test starts with no clicks waiting."""
    with celery_app.connection_for_write() as connection:
        connection.SimpleQueue(QUEUE).clear()
    yield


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
    """Redis without a server: ``SET``/``EXISTS`` for revoked tokens."""

    def __init__(self) -> None:
        """No keys yet."""
        self.keys: dict[str, int] = {}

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
    return fake


# Names that look public but point at this machine.
LOCAL_NAMES = {"localtest.me", "127.0.0.1.nip.io"}


def _fake_resolve(host: str) -> list[str]:
    """IP literals resolve to themselves, LOCAL_NAMES to 127.0.0.1, the rest public."""
    try:
        ipaddress.ip_address(host)
        return [host]
    except ValueError:
        return ["127.0.0.1" if host in LOCAL_NAMES else "93.184.216.34"]


@pytest.fixture(autouse=True)
def _fake_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """No real DNS lookups in tests."""
    monkeypatch.setattr("shortener.validations.url.resolve", _fake_resolve)


@pytest.fixture(autouse=True)
def _no_preview_service(monkeypatch: pytest.MonkeyPatch) -> None:
    """No preview service in tests: creating a URL gets no preview."""
    monkeypatch.setattr(
        "shortener.services.short_codes.create.add_preview.fetch_preview",
        lambda url: None,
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
