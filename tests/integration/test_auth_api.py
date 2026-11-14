"""Tests for registering and logging in with email and password."""

from typing import Any

import pytest
from django.test import Client

from accounts.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "a-long-test-password"


def _post(client: Client, route: str, **data: Any) -> Any:
    """POST JSON to ``/api/v1/users/<route>/``."""
    return client.post(f"/api/v1/users/{route}/", data, content_type="application/json")


def test_register_saves_the_user_with_a_hashed_password(client: Client) -> None:
    """201 with ``id`` and ``email``; the password is never sent back."""
    response = _post(client, "register", email="Ana@Example.com", password=PASSWORD)
    assert response.status_code == 201
    assert response.json()["message"] == "Account created."
    user = User.objects.get()
    assert response.json()["detail"] == {"id": user.pk, "email": "ana@example.com"}
    assert user.password != PASSWORD
    assert user.check_password(PASSWORD)


@pytest.mark.parametrize(
    ("data", "status"),
    [
        ({"email": "ana@example.com", "password": PASSWORD}, 400),
        ({"email": "not-an-email", "password": PASSWORD}, 400),
        ({"email": "bob@example.com"}, 400),
    ],
)
def test_register_refuses_used_or_bad_input(
    client: Client, data: dict[str, str], status: int
) -> None:
    """A used or bad email, or no password → 400 (the model's own checks)."""
    User.objects.create_user(email="ana@example.com", username="ana")
    assert _post(client, "register", **data).status_code == status


def test_login_returns_the_user(client: Client) -> None:
    """The right email and password give back ``id`` and ``email``."""
    user = User.objects.create_user(
        email="ana@example.com", username="ana", password=PASSWORD
    )
    response = _post(client, "login", email="ANA@example.com", password=PASSWORD)
    assert response.status_code == 200
    assert response.json()["message"] == "Logged in."
    assert response.json()["detail"] == {"id": user.pk, "email": "ana@example.com"}


@pytest.mark.parametrize(
    ("email", "password"),
    [("ana@example.com", "wrong-password"), ("nobody@example.com", PASSWORD)],
)
def test_wrong_login_returns_401(client: Client, email: str, password: str) -> None:
    """A wrong password or an unknown email → 401."""
    User.objects.create_user(email="ana@example.com", username="ana", password=PASSWORD)
    response = _post(client, "login", email=email, password=password)
    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong email or password."
