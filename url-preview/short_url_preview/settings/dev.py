"""
Django settings for short_url_preview project - Development.
"""

from .base import *  # noqa: F403  # pylint: disable=wildcard-import,unused-wildcard-import

DEBUG = True

# Development-specific settings
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Allow all hosts for development
ALLOWED_HOSTS = ["*"]
