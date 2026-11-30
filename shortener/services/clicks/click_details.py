"""Plain values from the request: a Celery task can't take the request."""

import logging
import uuid
from dataclasses import dataclass

from rest_framework.request import Request

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClickDetails:
    """Plain values from the request: a Celery task can't take the request."""

    ip_address: str | None
    user_agent: str
    referrer: str | None
    click_id: str | None

    @classmethod
    def from_request(cls, request: Request) -> "ClickDetails":
        """The IP comes from ``REMOTE_ADDR`` only: ``X-Forwarded-For`` can be faked."""
        return cls(
            ip_address=request.META.get("REMOTE_ADDR") or None,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            referrer=(request.META.get("HTTP_REFERER") or "")[:2048] or None,
            click_id=str(uuid.uuid4()),
        )
