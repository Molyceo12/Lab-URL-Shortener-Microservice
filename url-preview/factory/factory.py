"""Build the WSGI app for an environment: ``dev``, ``prod`` or ``test``."""

import os

from django.core.handlers.wsgi import WSGIHandler
from django.core.wsgi import get_wsgi_application

SETTINGS = {
    "dev": "short_url_preview.settings.dev",
    "prod": "short_url_preview.settings.prod",
    "test": "short_url_preview.settings.dev",
}


def create_app(env: str | None = None) -> WSGIHandler:
    """The WSGI app with ``env``'s settings (default ``DJANGO_ENV``, else dev)."""
    env = env or os.environ.get("DJANGO_ENV", "dev")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", SETTINGS.get(env, SETTINGS["dev"]))
    return get_wsgi_application()
