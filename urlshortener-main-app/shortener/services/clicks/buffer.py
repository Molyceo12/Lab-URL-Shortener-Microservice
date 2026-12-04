"""Clicks wait in a durable RabbitMQ queue until a Celery task saves them in bulk.

A click is acked only after it's saved, and its ``click_id`` stops a resent one
being counted twice: nothing is lost or doubled.
"""

from dataclasses import asdict

from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush_batch import flush_batch
from url_shortener.celery import app

QUEUE = "clicks"
BATCH_SIZE = 20


def push(url_id: int, details: ClickDetails) -> int:
    """Add one click; how many now wait."""
    with (
        app.connection_for_write() as connection,
        connection.SimpleQueue(QUEUE) as queue,
    ):
        queue.put({"url_id": url_id, "details": asdict(details)})
        return int(queue.qsize())


def drain() -> int:
    """Save every waiting click in one insert; a failed save puts them back."""
    with (
        app.connection_for_write() as connection,
        connection.SimpleQueue(QUEUE) as queue,
    ):
        messages = []
        while True:
            try:
                messages.append(queue.get_nowait())
            except queue.Empty:
                break
        clicks = [
            (m.payload["url_id"], ClickDetails(**m.payload["details"]))
            for m in messages
        ]
        try:
            flush_batch(clicks)
        except BaseException:
            for message in messages:
                message.requeue()
            raise
        for message in messages:
            message.ack()
        return len(messages)
