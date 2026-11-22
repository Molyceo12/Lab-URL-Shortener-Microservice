"""API errors (``errors``) and DRF's error handler (``handler``)."""

# Only the errors here: the handler imports DRF views, which import our auth class.
from url_shortener.exceptions.errors import (
    Conflict,
    ErrorSerializer,
    Gone,
    ServiceUnavailable,
)

__all__ = ["Conflict", "ErrorSerializer", "Gone", "ServiceUnavailable"]
