"""``POST /api/v1/auth/logout/``: access token revoked in Redis, refresh blacklisted."""

from typing import Any

import pytest
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

LOGOUT = "/api/v1/auth/logout/"
REFRESH = "/api/v1/auth/refresh/"

pytestmark = pytest.mark.django_db


class FakeRedis:
    """Records ``SET key value EX seconds``; tests have no Redis server."""

    def __init__(self) -> None:
        """No keys yet."""
        self.keys: dict[str, int] = {}

    def set(self, key: str, _value: int, ex: int) -> None:
        """Keep the key and its TTL."""
        self.keys[key] = ex


@pytest.fixture(name="redis")
def fixture_redis(monkeypatch: pytest.MonkeyPatch) -> FakeRedis:
    """Logout talks to this instead of Redis."""
    fake = FakeRedis()
    monkeypatch.setattr(
        "accounts.services.tokens.get_redis_connection", lambda alias: fake
    )
    return fake


def _logout(client: Client, refresh: RefreshToken, access: Any) -> Any:
    """Log out with ``refresh``, sending ``access`` in the header."""
    return client.post(
        LOGOUT,
        {"refresh": str(refresh)},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {access}",
    )


def _refresh(client: Client, refresh: RefreshToken) -> int:
    """Status of a refresh with ``refresh``."""
    body = {"refresh": str(refresh)}
    return client.post(REFRESH, body, content_type="application/json").status_code


def test_logout_revokes_access_and_blacklists_refresh(
    client: Client, me: User, redis: FakeRedis
) -> None:
    """200; the access jti is in Redis until it expires; the refresh is dead."""
    refresh = RefreshToken.for_user(me)
    access = refresh.access_token
    response = _logout(client, refresh, access)
    assert response.status_code == 200
    assert response.json() == {"message": "Logged out."}
    [(key, ttl)] = redis.keys.items()
    assert key == f"revoked:{access['jti']}"
    assert 890 < ttl <= 900
    assert _refresh(client, refresh) == 401


@pytest.mark.usefixtures("redis")
def test_someone_elses_refresh_token_gets_400(client: Client, me: User) -> None:
    """You can only log out your own session."""
    other = User.objects.create_user(email="ana@example.com", username="ana")
    mine = RefreshToken.for_user(me).access_token
    response = _logout(client, RefreshToken.for_user(other), mine)
    assert response.status_code == 400
    assert _refresh(client, RefreshToken.for_user(other)) == 200


@pytest.mark.usefixtures("redis")
def test_no_access_token_or_bad_refresh_gets_401(client: Client, me: User) -> None:
    """Logout needs the access token, and a real refresh token."""
    body = {"refresh": str(RefreshToken.for_user(me))}
    assert client.post(LOGOUT, body, content_type="application/json").status_code == 401
    access = RefreshToken.for_user(me).access_token
    bad = client.post(
        LOGOUT,
        {"refresh": "not-a-token"},
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {access}",
    )
    assert bad.status_code == 401


def test_redis_down_gets_503_and_changes_nothing(
    client: Client, me: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fail closed: never "logged out" when the access token wasn't revoked."""

    def down(alias: str) -> None:
        raise RedisConnectionError(alias)

    monkeypatch.setattr("accounts.services.tokens.get_redis_connection", down)
    refresh = RefreshToken.for_user(me)
    assert _logout(client, refresh, refresh.access_token).status_code == 503
    assert _refresh(client, refresh) == 200
