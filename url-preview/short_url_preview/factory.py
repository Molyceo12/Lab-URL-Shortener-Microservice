"""Build the WSGI app for an environment: ``dev``, ``prod`` or ``test``."""

import os

from django.core.handlers.wsgi import WSGIHandler
from django.core.wsgi import get_wsgi_application

from short_url_preview.network.tracing import setup_tracing

SETTINGS = {
    "dev": "short_url_preview.settings.dev",
    "prod": "short_url_preview.settings.prod",
    "test": "short_url_preview.settings.dev",
}


def create_app(env: str | None = None) -> WSGIHandler:
    """The WSGI app with ``env``'s settings (default ``DJANGO_ENV``, else dev)."""
    env = env or os.environ.get("DJANGO_ENV", "dev")
    # Set, not setdefault: a DJANGO_SETTINGS_MODULE left in .env mustn't override it.
    os.environ["DJANGO_SETTINGS_MODULE"] = SETTINGS.get(env, SETTINGS["dev"])
    setup_tracing()
    return get_wsgi_application()
