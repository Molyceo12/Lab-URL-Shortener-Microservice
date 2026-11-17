"""Tests for ``POST /api/v1/account/upgrade/``."""

from typing import Any

import pytest
from django.test import Client
from rest_framework.exceptions import ValidationError

from accounts.models import User
from accounts.serializers import UpgradeSerializer

pytestmark = pytest.mark.django_db

PATH = "/api/v1/account/upgrade/"


def _upgrade(client: Client, **data: Any) -> Any:
    """POST a payment id and the Premium plan, changed by ``data``."""
    body = {"payment_id": "pay_123", "plan": "premium", **data}
    return client.post(PATH, body, content_type="application/json")


def test_free_user_upgrades_to_premium(auth_client: Client, me: User) -> None:
    """Any ``payment_id`` makes a Free user Premium."""
    response = _upgrade(auth_client)
    assert response.status_code == 200
    assert response.json()["message"] == "Upgraded to Premium."
    assert response.json() == {"message": "Upgraded to Premium.", "tier": "premium"}
    me.refresh_from_db()
    assert me.tier == User.Tier.PREMIUM
    assert me.is_premium


def test_premium_user_moves_back_to_free(auth_client: Client, me: User) -> None:
    """``plan: free`` needs no payment and makes a Premium user Free."""
    me.tier = User.Tier.PREMIUM
    me.save()
    response = auth_client.post(PATH, {"plan": "free"}, content_type="application/json")
    assert response.json() == {"message": "Moved back to Free.", "tier": "free"}
    me.refresh_from_db()
    assert (me.tier, me.is_premium) == (User.Tier.FREE, False)


@pytest.mark.parametrize(
    ("tier", "plan", "field"),
    [
        (User.Tier.FREE, "free", "plan"),
        (User.Tier.PREMIUM, "premium", "plan"),
        (User.Tier.ADMIN, "free", "tier"),
    ],
)
def test_same_plan_or_admin_is_refused(
    auth_client: Client, me: User, tier: str, plan: str, field: str
) -> None:
    """Moving to the plan you have is 400; so is changing Admin's tier."""
    me.tier = tier
    me.save()
    response = _upgrade(auth_client, plan=plan)
    assert response.status_code == 400
    assert field in response.json()


def test_premium_needs_a_payment_id_and_a_plan_is_required(auth_client: Client) -> None:
    """No plan → 400; Premium without ``payment_id`` → 400."""
    assert "plan" in auth_client.post(PATH, {}, content_type="application/json").json()
    no_payment = auth_client.post(
        PATH, {"plan": "premium"}, content_type="application/json"
    )
    assert no_payment.json() == {"payment_id": ["Needed to upgrade to Premium."]}


@pytest.mark.parametrize("plan", ["admin", "gold"])
def test_only_free_and_premium_can_be_chosen(auth_client: Client, plan: str) -> None:
    """Admin is not for sale; unknown plans are refused."""
    response = _upgrade(auth_client, plan=plan)
    assert response.status_code == 400
    assert "plan" in response.json()


def test_upgrade_needs_a_token(client: Client) -> None:
    """Anonymous → ``401``."""
    assert _upgrade(client).status_code == 401


def test_second_upgrade_at_the_same_moment_is_refused(me: User) -> None:
    """The first upgrade saved Premium after the second read Free: 400."""
    stale = User.objects.get(pk=me.pk)
    User.objects.filter(pk=me.pk).update(tier=User.Tier.PREMIUM)
    with pytest.raises(ValidationError):
        UpgradeSerializer().update(stale, {"plan": User.Tier.PREMIUM})
