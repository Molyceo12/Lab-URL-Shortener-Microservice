"""Count wrong passwords per email for ``LoginEmailThrottle``."""

from typing import Any

from rest_framework import generics
from rest_framework.request import Request

from url_shortener.utils.throttles import LoginEmailThrottle


class CountFailedLoginsMixin(generics.GenericAPIView[Any]):
    """401 → one more failure for the email; 200 → its failures are cleared."""

    def finalize_response(
        self, request: Request, response: Any, *args: Any, **kwargs: Any
    ) -> Any:
        """Only the password check's outcome counts, not 429s or bad bodies."""
        throttle = LoginEmailThrottle()
        if response.status_code == 401:
            throttle.record_failure(request, self)
        elif response.status_code == 200:
            throttle.reset(request, self)
        return super().finalize_response(request, response, *args, **kwargs)
