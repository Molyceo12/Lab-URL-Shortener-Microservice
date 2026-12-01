"""401, 403 and 429 write one security WARNING with the request's facts."""

import logging

import pytest
from django.test import Client

from tests.helpers import make_url

LOGIN = "/api/v1/auth/login/"


def _warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """The security warnings written so far."""
    return [
        r
        for r in caplog.records
        if r.levelname == "WARNING" and r.getMessage().startswith("Security:")
    ]


def _login(client: Client) -> int:
    """A login with a wrong password; its status code."""
    body = {"email": "nobody@example.com", "password": "s3cret-Wrong!"}
    return client.post(LOGIN, body, content_type="application/json").status_code


@pytest.mark.django_db
def test_wrong_login_logs_a_401_warning_without_the_password(
    client: Client, caplog: pytest.LogCaptureFixture
) -> None:
    """Status, path, ip and anonymous user are logged; the password is not."""
    assert _login(client) == 401
    [record] = _warnings(caplog)
    assert (record.status, record.path, record.ip, record.user) == (  # type: ignore[attr-defined]
        401,
        LOGIN,
        "127.0.0.1",
        None,
    )
    assert "s3cret-Wrong!" not in caplog.text


@pytest.mark.django_db
def test_free_user_on_analytics_logs_a_403_warning(
    auth_client: Client, caplog: pytest.LogCaptureFixture
) -> None:
    """A Free user asking for analytics is refused and logged with their id."""
    url = make_url()
    path = f"/api/v1/analytics/{url.short_code}/"
    assert auth_client.get(path).status_code == 403
    [record] = _warnings(caplog)
    assert (record.status, record.user) == (403, url.owner_id)  # type: ignore[attr-defined]


@pytest.mark.django_db
def test_rate_limited_login_logs_a_429_warning(
    client: Client, caplog: pytest.LogCaptureFixture
) -> None:
    """The 6th login in a minute is refused (429) and logged."""
    for _ in range(5):
        _login(client)
    assert _login(client) == 429
    assert _warnings(caplog)[-1].status == 429  # type: ignore[attr-defined]
