"""BRIN index on ``Click.clicked_at``, PostgreSQL only.

Clicks are inserted in time order, so a BRIN index (a few pages, not one entry
per row) is enough for date-range scans over all clicks. SQLite (tests, local
runs) has no BRIN, so there this migration does nothing.
"""

from django.db import migrations

INDEX = "click_clicked_at_brin"


def create_brin(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Add the index on PostgreSQL."""
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(
            f"CREATE INDEX IF NOT EXISTS {INDEX} "
            "ON shortener_click USING brin (clicked_at)"
        )


def drop_brin(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Remove it again when the migration is undone."""
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(f"DROP INDEX IF EXISTS {INDEX}")


class Migration(migrations.Migration):

    dependencies = [("shortener", "0010_owner_indexes")]

    operations = [migrations.RunPython(create_brin, drop_brin)]
