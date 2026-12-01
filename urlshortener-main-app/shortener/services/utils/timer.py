"""Timer utilities for the click buffer."""

import threading

from shortener.services.clicks.flush import flush

FLUSH_INTERVAL_SECONDS = 5

# The running timer, kept in a dict so the functions can replace it without ``global``.
_state: dict[str, threading.Timer | None] = {"timer": None}


def _start_timer() -> None:
    """Start the periodic flush timer on first use."""
    if _state["timer"] is None:
        _arm()


def _arm() -> None:
    """Schedule the next flush."""
    timer = threading.Timer(FLUSH_INTERVAL_SECONDS, _flush_on_timer)
    timer.daemon = True
    timer.start()
    _state["timer"] = timer


def _flush_on_timer() -> None:
    """Flush on a schedule, then re-arm the timer."""
    flush()
    _arm()
