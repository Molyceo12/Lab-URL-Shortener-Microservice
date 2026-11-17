"""Pages of short URLs with one message for the whole page."""

from typing import Any

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from shortener.utils.messages import SHORT_URL_MESSAGES


class ShortURLPagination(PageNumberPagination):
    """``{"message", "count", "next", "previous", "results"}``, 20 per page."""

    def get_paginated_response(self, data: Any) -> Response:
        """The page's message first; the items carry none."""
        response = super().get_paginated_response(data)
        response.data = {"message": SHORT_URL_MESSAGES["list"], **response.data}
        return response

    def get_paginated_response_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
        """Swagger shows the ``message`` too."""
        result = super().get_paginated_response_schema(schema)
        message = {"type": "string", "example": SHORT_URL_MESSAGES["list"]}
        result["properties"] = {"message": message, **result["properties"]}
        return result
