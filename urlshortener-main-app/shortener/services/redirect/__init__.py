"""Follow a short URL: Redis first, the database on a miss; the click goes to Celery."""

from shortener.services.redirect.follow import shorturl_redirect

__all__ = ["shorturl_redirect"]
