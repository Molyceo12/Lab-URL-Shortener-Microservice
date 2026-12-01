"""Every short URL needs an owner.

URLs made before login existed have none; they can't be given one, so they go.
"""

from typing import Any

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def delete_ownerless(apps: Any, schema_editor: Any) -> None:
    """Remove the short URLs (and their clicks) that have no owner."""
    apps.get_model("shortener", "ShortURL").objects.filter(owner__isnull=True).delete()


class Migration(migrations.Migration):
    """Drop ownerless URLs, then make ``owner`` required."""

    dependencies = [
        ("shortener", "0006_one_short_url_per_owner_and_url"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(delete_ownerless, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="shorturl", name="one_short_url_per_url_without_owner"
        ),
        migrations.AlterField(
            model_name="shorturl",
            name="owner",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="short_urls",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
