"""Tests for the custom ``User`` model and its admin."""

import pytest
from django.db import IntegrityError

from accounts.models import User


def _user(email: str = "ana@example.com", **fields: object) -> User:
    """Save a user with a username derived from the email."""
    return User.objects.create_user(
        email=email, username=email.split("@")[0], password=None, **fields
    )


@pytest.mark.django_db
def test_email_is_saved_lowercase_and_unique() -> None:
    """``Ana@Example.com`` is saved lowercase, so the same email can't come back."""
    assert _user("Ana@Example.com").email == "ana@example.com"
    with pytest.raises(IntegrityError):
        User.objects.create_user(email="ANA@example.com", username="other")


@pytest.mark.django_db
def test_is_premium_follows_the_tier() -> None:
    """``premium`` turns ``is_premium`` on, ``free`` off, even in a bulk update that
    skips ``save()``; ``admin`` gives no rights."""
    user = _user(tier=User.Tier.PREMIUM)
    user.refresh_from_db()
    assert user.is_premium is True
    User.objects.filter(pk=user.pk).update(tier=User.Tier.FREE)
    user.refresh_from_db()
    assert user.is_premium is False
    # tier=admin is a business tier: no admin rights, not premium.
    admin = _user("boss@example.com", tier=User.Tier.ADMIN)
    assert (admin.is_staff, admin.is_superuser, admin.is_premium) == (False,) * 3


@pytest.mark.django_db
def test_email_is_unique_in_any_case_without_save() -> None:
    """The database refuses ``ANA@example.com`` when ``ana@example.com`` exists."""
    _user()
    with pytest.raises(IntegrityError):
        User.objects.bulk_create([User(email="ANA@example.com", username="ana2")])
