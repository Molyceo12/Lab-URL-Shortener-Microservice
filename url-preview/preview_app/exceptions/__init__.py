"""The preview app's API errors and the rule for transient fetch errors."""

from preview_app.exceptions.errors import (
    BlockedURL,
    DomainUnavailable,
    FetchFailed,
    NotHTML,
)
from preview_app.exceptions.transient import is_transient

__all__ = [
    "BlockedURL",
    "DomainUnavailable",
    "FetchFailed",
    "NotHTML",
    "is_transient",
]
