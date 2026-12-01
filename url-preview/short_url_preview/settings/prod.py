"""
Django settings for short_url_preview project - Production.
"""

import os

from .base import *  # noqa: F403  # pylint: disable=wildcard-import,unused-wildcard-import
from .base import BASE_DIR

DEBUG = False

# Security settings
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Use environment variables for allowed hosts
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "").split(",")

# Static files
STATIC_ROOT = BASE_DIR / "staticfiles"
