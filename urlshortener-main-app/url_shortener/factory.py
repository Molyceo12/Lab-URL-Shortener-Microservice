"""Application factory: one place that builds the app for a mode.

Gunicorn calls it directly, e.g. ``create_app('dev')``, so the factory, not
Docker, picks the settings and the env file. ``create_app()`` keeps what the
environment already says (``manage.py`` sets dev), else production.
"""

import os

from django.core.handlers.wsgi import WSGIHandler
from django.core.wsgi import get_wsgi_application

from url_shortener.network.tracing import setup_tracing

SETTINGS = {
    "prod": "url_shortener.settings.prod",
    "dev": "url_shortener.settings.dev",
}


def create_app(mode: str | None = None, env_file: str | None = None) -> WSGIHandler:
    """The WSGI app for ``mode`` (``"prod"`` or ``"dev"``) and its env file."""
    if mode is None:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", SETTINGS["prod"])
    else:
        os.environ["DJANGO_SETTINGS_MODULE"] = SETTINGS[mode]
    if env_file:
        os.environ["ENV_FILE"] = env_file
    setup_tracing()
    return get_wsgi_application()
