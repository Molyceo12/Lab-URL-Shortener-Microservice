"""Production (Docker, server): debug pages off, HTTPS settings from ``.env``."""

from decouple import Csv, config

from .base import *  # noqa: F403  # pylint: disable=wildcard-import,unused-wildcard-import
from .base import BASE_DIR

DEBUG = False

# Off by default: the gateway serves plain http://localhost and the main app calls
# http://preview:8001 inside Docker. A real server behind HTTPS turns them on in .env.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=False, cast=bool)
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = config(
    "SECURE_COOKIES", default=False, cast=bool
)
SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=0, cast=int)
SECURE_CONTENT_TYPE_NOSNIFF = True

ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,traefik", cast=Csv())

STATIC_ROOT = BASE_DIR / "staticfiles"
