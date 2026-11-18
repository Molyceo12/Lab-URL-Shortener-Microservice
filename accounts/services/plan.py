"""Move a user between Free and Premium."""

from django.db import transaction

from accounts.models import User
from accounts.validations.plan import check_plan_change


def change_plan(user: User, plan: str) -> User:
    """Save the new tier; the database sets ``is_premium``.

    The user's row is locked while it is checked and saved, so two changes at
    the same moment can't both pass.
    """
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        check_plan_change(user, plan)
        user.tier = plan
        user.save()
    return user
