"""Timer utilities for the click buffer."""

import threading

from shortener.services.clicks.flush import flush

FLUSH_INTERVAL_SECONDS = 5

_timer: threading.Timer | None = None


def _start_timer() -> None:
    """Start the periodic flush timer on first use."""
    global _timer
    if _timer is None:
        _timer = threading.Timer(FLUSH_INTERVAL_SECONDS, _flush_on_timer)
        _timer.daemon = True
        _timer.start()


def _flush_on_timer() -> None:
    """Flush on a schedule, then re-arm the timer."""
    global _timer
    flush()
    _timer = threading.Timer(FLUSH_INTERVAL_SECONDS, _flush_on_timer)
    _timer.daemon = True
    _timer.start()
