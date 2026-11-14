"""WSGI entry point (used by Gunicorn and ``runserver``): exposes ``application``."""

from url_shortener.factory import create_app

application = create_app()
