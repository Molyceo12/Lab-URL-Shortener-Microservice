"""Generic circuit-breaker utilities used throughout the project."""

from .core import breaker, call_cache, is_open, reset, trip
from .factory import DEFAULT_COOLDOWN, build_breaker
from .shared import SharedBreaker

__all__ = [
    "DEFAULT_COOLDOWN",
    "SharedBreaker",
    "build_breaker",
    "breaker",
    "call_cache",
    "is_open",
    "reset",
    "trip",
]
