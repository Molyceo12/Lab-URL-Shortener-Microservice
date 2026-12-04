"""
Django settings for short_url_preview project - Development.
"""

from decouple import Csv, config

from .base import *  # noqa: F403  # pylint: disable=wildcard-import,unused-wildcard-import

DEBUG = True

# Development-specific settings
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Explicit hosts even in dev: a dev server can end up on the internet.
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,traefik", cast=Csv())
