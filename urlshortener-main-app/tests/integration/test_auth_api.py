"""Tests for ``/api/v1/auth/``: register, login, refresh."""

from types import SimpleNamespace
from typing import Any

import pytest
from django.test import Client
from rest_framework.exceptions import ValidationError

from accounts.models import User
from accounts.serializers import RegisterSerializer
from tests.helpers import make_url

pytestmark = pytest.mark.django_db

PASSWORD = "long-test-pass-42"


def _register(client: Client, **data: Any) -> Any:
    """POST a valid new account, changed by ``data``."""
    body = {"email": "Ann@Example.com", "username": "ann", "password": PASSWORD, **data}
    return client.post("/api/v1/auth/register/", body, content_type="application/json")


def test_register_creates_a_free_user_with_a_hashed_password(client: Client) -> None:
    """201 with the user (no password); the password is saved hashed."""
    response = _register(client, tier="premium")
    assert response.status_code == 201
    assert response.json() == {
        "message": "Account created.",
        "email": "ann@example.com",
        "username": "ann",
        "tier": "free",
    }
    user = User.objects.get(email="ann@example.com")
    assert user.password != PASSWORD
    assert user.check_password(PASSWORD)


@pytest.mark.parametrize(
    ("data", "field", "text"),
    [
        (
            {"email": "TAKEN@example.com"},
            "email",
            "A user with this email already exists.",
        ),
        ({"password": "short"}, "password", "This password is too short."),
        ({"password": "ann@example.com"}, "password", "too similar"),
        ({"username": ""}, "username", "This field may not be blank."),
    ],
)
def test_register_refuses_bad_input(
    client: Client, data: dict[str, str], field: str, text: str
) -> None:
    """400 for a taken email (any case), a weak password or a missing field."""
    User.objects.create_user(
        email="taken@example.com", username="taken", password=PASSWORD
    )
    response = _register(client, **data)
    assert response.status_code == 400
    assert text in " ".join(response.json()[field])
    assert User.objects.count() == 1


@pytest.fixture(name="user")
def fixture_user() -> User:
    """A saved user who can log in with ``PASSWORD``."""
    return User.objects.create_user(
        email="ann@example.com", username="ann", password=PASSWORD
    )


def _login(client: Client, email: str = "ann@example.com", **data: Any) -> Any:
    """POST email + password to the login endpoint."""
    body = {"email": email, "password": PASSWORD, **data}
    return client.post("/api/v1/auth/login/", body, content_type="application/json")


def _refresh(client: Client, token: str) -> Any:
    """POST a refresh token to get a new access token."""
    body = {"refresh": token}
    return client.post("/api/v1/auth/refresh/", body, content_type="application/json")


@pytest.mark.usefixtures("user")
@pytest.mark.parametrize("email", ["ann@example.com", "ANN@Example.com"])
def test_login_returns_access_and_refresh_tokens(client: Client, email: str) -> None:
    """Right password (email in any case) → both tokens in cookies, none in JSON."""
    response = _login(client, email)
    assert response.status_code == 200
    assert response.json() == {"message": "Logged in."}
    cookie = response.cookies["refresh"]
    assert cookie["httponly"] is True
    assert (cookie["samesite"], cookie["path"]) == ("Strict", "/api/v1/auth/")
    access = response.cookies["access"]
    assert access.value
    assert (access["httponly"], access["samesite"], access["path"]) == (
        True,
        "Strict",
        "/",
    )
    assert access["max-age"] == 300


@pytest.mark.usefixtures("user")
def test_access_cookie_logs_requests_in(client: Client) -> None:
    """No header: the browser's ``access`` cookie is enough, as in Swagger."""
    assert client.get("/api/v1/urls/").status_code == 401
    _login(client)
    assert client.get("/api/v1/urls/").status_code == 200


@pytest.mark.usefixtures("user")
def test_refresh_replaces_the_access_cookie(client: Client) -> None:
    """An expired access cookie is overwritten by the refreshed token."""
    _login(client)
    client.cookies["access"] = "expired"
    assert client.get("/api/v1/urls/").status_code == 401
    response = client.post("/api/v1/auth/refresh/")
    assert response.cookies["access"].value != "expired"
    assert client.get("/api/v1/urls/").status_code == 200


@pytest.mark.usefixtures("user")
@pytest.mark.parametrize("email", ["ann@example.com", "nobody@example.com"])
def test_wrong_login_gets_401_with_one_message(client: Client, email: str) -> None:
    """Wrong password and unknown email look the same, so emails can't be guessed."""
    response = _login(client, email, password="not-the-password")
    assert response.status_code == 401
    assert response.json()["detail"] == (
        "No active account found with the given credentials"
    )


@pytest.mark.usefixtures("user")
def test_refresh_gives_a_new_access_token(client: Client) -> None:
    """The login cookie is sent by itself: no body needed → a new access cookie."""
    _login(client)
    response = client.post("/api/v1/auth/refresh/")
    assert response.status_code == 200
    assert response.json() == {"message": "Token refreshed."}
    assert response.cookies["access"].value


@pytest.mark.usefixtures("user")
def test_refresh_rotates_the_refresh_token(client: Client) -> None:
    """Refreshing sets a new refresh cookie; the old token then gets 401."""
    old = _login(client).cookies["refresh"].value
    new = _refresh(client, old).cookies["refresh"].value
    assert new != old
    assert _refresh(client, old).status_code == 401
    assert _refresh(client, new).status_code == 200


@pytest.mark.usefixtures("user")
def test_sixth_login_in_a_minute_gets_429(client: Client) -> None:
    """5 tries pass (even wrong ones); the 6th is refused, even if it is right."""
    for _ in range(5):
        assert _login(client, password="wrong-guess").status_code == 401
    response = _login(client)
    assert response.status_code == 429
    assert response.json()["detail"].startswith("Request was throttled.")


@pytest.mark.usefixtures("user")
def test_fake_forwarded_ips_still_get_429(client: Client) -> None:
    """A new ``X-Forwarded-For`` on every try doesn't reset the limit."""
    for n in range(5):
        client.defaults["HTTP_X_FORWARDED_FOR"] = f"10.0.0.{n}"
        assert _login(client, password="wrong-guess").status_code == 401
    client.defaults["HTTP_X_FORWARDED_FOR"] = "10.0.0.99"
    assert _login(client).status_code == 429


def test_sixth_register_gets_429(client: Client) -> None:
    """Register: 5 tries per 3 minutes per IP."""
    path = "/api/v1/auth/register/"
    for _ in range(5):
        assert client.post(path, {}, content_type="application/json").status_code == 400
    assert client.post(path, {}, content_type="application/json").status_code == 429


@pytest.mark.usefixtures("user")
def test_twenty_wrong_from_many_ips_blocks_the_email(client: Client) -> None:
    """20 wrong passwords per 10 min per email, even from 20 IPs; any case."""
    for n in range(20):
        response = client.post(
            "/api/v1/auth/login/",
            {"email": "ANN@example.com", "password": "wrong-guess"},
            content_type="application/json",
            REMOTE_ADDR=f"10.0.0.{n}",
        )
        assert response.status_code == 401
    response = client.post(
        "/api/v1/auth/login/",
        {"email": "ann@example.com", "password": PASSWORD},
        content_type="application/json",
        REMOTE_ADDR="10.0.0.99",
    )
    assert response.status_code == 429


def _login_from(client: Client, ip: str, password: str = PASSWORD) -> int:
    """Login status for ``ann@example.com`` from ``ip``."""
    body = {"email": "ann@example.com", "password": password}
    return client.post(
        "/api/v1/auth/login/", body, content_type="application/json", REMOTE_ADDR=ip
    ).status_code


@pytest.mark.usefixtures("user")
def test_right_passwords_dont_count_for_the_email(client: Client) -> None:
    """Only wrong passwords count: 6 good logins in a row all pass."""
    assert [_login_from(client, f"10.0.1.{n}") for n in range(6)] == [200] * 6


@pytest.mark.usefixtures("user")
def test_right_password_clears_the_failures(client: Client) -> None:
    """4 wrong, 1 right, 4 wrong → still no 429: the right one reset the count."""
    for n in range(4):
        assert _login_from(client, f"10.0.2.{n}", "wrong-guess") == 401
    assert _login_from(client, "10.0.2.50") == 200
    for n in range(4):
        assert _login_from(client, f"10.0.3.{n}", "wrong-guess") == 401


@pytest.mark.parametrize("path", ["/api/v1/auth/login/", "/api/v1/auth/register/"])
def test_redis_down_fails_closed(client: Client, settings: Any, path: str) -> None:
    """Rate limit counts unreachable → ``503``, not an unlimited login."""
    settings.CACHES = {
        **settings.CACHES,
        "throttle": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": "redis://localhost:1/0",
        },
    }
    body = {"email": "ann@example.com", "password": PASSWORD}
    assert client.post(path, body, content_type="application/json").status_code == 503


def test_refresh_is_rate_limited(client: Client) -> None:
    """Refresh is throttled at 20/min per IP; after 20 requests it returns 429."""
    path = "/api/v1/auth/refresh/"
    statuses = []
    for _ in range(25):
        response = client.post(path, {}, content_type="application/json")
        statuses.append(response.status_code)
    assert statuses.count(400) == 20
    assert statuses.count(429) == 5


def test_register_block_lasts_3_minutes(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Still refused 2 minutes later; allowed again after 3."""
    now = [1000.0]
    # The window is the counter key's expiry, so move the test cache's clock.
    clock = SimpleNamespace(time=lambda: now[0])
    monkeypatch.setattr("django.core.cache.backends.locmem.time", clock)
    monkeypatch.setattr("django.core.cache.backends.base.time", clock)
    path = "/api/v1/auth/register/"
    for _ in range(5):
        client.post(path, {}, content_type="application/json")
    now[0] += 120
    assert client.post(path, {}, content_type="application/json").status_code == 429
    now[0] += 61
    assert client.post(path, {}, content_type="application/json").status_code == 400


def test_redirect_is_never_rate_limited(client: Client) -> None:
    """Public short links always work: 25 visits in a row all redirect."""
    make_url()
    for _ in range(25):
        assert client.get("/abc1234/").status_code == 302


def test_bad_tokens_get_401(client: Client) -> None:
    """A broken refresh token, or a broken access token on any API call → 401."""
    assert _refresh(client, "not-a-token").status_code == 401
    response = client.get("/api/v1/urls/", HTTP_AUTHORIZATION="Bearer not-a-token")
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("taken", "field"),
    [({"email": "ANN@example.com"}, "email"), ({"username": "ann"}, "username")],
)
def test_register_taken_at_the_same_moment_is_400(
    taken: dict[str, str], field: str
) -> None:
    """Another sign-up saved the same email (or username) after our check: 400."""
    User.objects.create_user(
        **{"email": "other@example.com", "username": "other", **taken}
    )
    data = {"email": "ann@example.com", "username": "ann", "password": PASSWORD}
    with pytest.raises(ValidationError) as error:
        RegisterSerializer().create(data)
    assert field in error.value.detail
