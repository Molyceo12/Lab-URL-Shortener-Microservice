"""Logout: access token revoked in Redis, refresh blacklisted, checked per request."""

from typing import Any

import pytest
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from tests.conftest import FakeRedis

LOGOUT = "/api/v1/auth/logout/"
REFRESH = "/api/v1/auth/refresh/"
URLS = "/api/v1/urls/"

pytestmark = pytest.mark.django_db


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


def _list(client: Client, access: Any) -> int:
    """Status of ``GET /api/v1/urls/`` with ``access``."""
    return client.get(URLS, HTTP_AUTHORIZATION=f"Bearer {access}").status_code


def _redis_down(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every Redis call fails."""

    def down(alias: str) -> None:
        raise RedisConnectionError(alias)

    monkeypatch.setattr("accounts.services.tokens.get_redis_connection", down)


def test_logout_revokes_access_and_blacklists_refresh(
    client: Client, me: User, redis: FakeRedis
) -> None:
    """200; access jti in Redis until it expires; both tokens then get 401."""
    refresh = RefreshToken.for_user(me)
    access = refresh.access_token
    assert _list(client, access) == 200
    response = _logout(client, refresh, access)
    assert response.status_code == 200
    assert response.json() == {"message": "Logged out."}
    [(key, ttl)] = redis.keys.items()
    assert key == f"revoked:{access['jti']}"
    assert 290 < ttl <= 300
    assert _refresh(client, refresh) == 401
    assert _list(client, access) == 401
    assert _logout(client, refresh, access).status_code == 401


def test_someone_elses_refresh_token_gets_400(client: Client, me: User) -> None:
    """You can only log out your own session."""
    other = User.objects.create_user(email="ana@example.com", username="ana")
    mine = RefreshToken.for_user(me).access_token
    response = _logout(client, RefreshToken.for_user(other), mine)
    assert response.status_code == 400
    assert _refresh(client, RefreshToken.for_user(other)) == 200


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
    """Fail closed: no logout and no API access while Redis can't be asked."""
    _redis_down(monkeypatch)
    refresh = RefreshToken.for_user(me)
    assert _logout(client, refresh, refresh.access_token).status_code == 503
    assert _list(client, refresh.access_token) == 503
    assert _refresh(client, refresh) == 200


def test_logout_reads_and_deletes_the_cookies(client: Client, me: User) -> None:
    """No body or header: both tokens come from cookies, which are then deleted."""
    refresh = RefreshToken.for_user(me)
    client.cookies["refresh"] = str(refresh)
    client.cookies["access"] = str(refresh.access_token)
    response = client.post(LOGOUT)
    assert response.status_code == 200
    assert response.cookies["refresh"].value == ""
    assert response.cookies["access"].value == ""
    assert _refresh(client, refresh) == 401
