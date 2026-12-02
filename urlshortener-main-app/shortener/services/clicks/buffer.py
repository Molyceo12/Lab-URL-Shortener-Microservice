"""Clicks wait in a Redis list until a Celery task saves them in bulk.

Redis keeps them, not web memory, so a restarted web container loses nothing.
"""

import json
from dataclasses import asdict

from django_redis import get_redis_connection

from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush_batch import flush_batch

KEY = "clicks:buffer"
BATCH_SIZE = 20
# One flush saves at most this many per bulk insert, then loops until empty.
POP_SIZE = 100


def push(url_id: int, details: ClickDetails) -> int:
    """Add one click to the list; the list's new length."""
    entry = json.dumps({"url_id": url_id, **asdict(details)})
    return int(get_redis_connection("default").rpush(KEY, entry))


def drain() -> int:
    """Save every waiting click in bulk; how many were saved.

    ``LPOP`` hands each click to one caller only, so two flushes at once are safe.
    """
    client = get_redis_connection("default")
    saved = 0
    while entries := client.lpop(KEY, POP_SIZE):
        batch = []
        for entry in entries:
            fields = json.loads(entry)
            url_id = fields.pop("url_id")
            batch.append((url_id, ClickDetails(**fields)))
        flush_batch(batch)
        saved += len(batch)
    return saved
