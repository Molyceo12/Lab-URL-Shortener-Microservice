"""App configuration for the shortener app."""

from importlib import import_module

from django.apps import AppConfig


class ShortenerConfig(AppConfig):
    """Registers the shortener app with Django."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "shortener"

    def ready(self) -> None:
        """Connect the signals that clear the cache when a short URL changes."""
        import_module("shortener.signals")
