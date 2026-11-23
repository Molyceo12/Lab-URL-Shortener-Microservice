"""Pages of short URLs with one message for the whole page."""

from typing import TYPE_CHECKING, Any

from django.core.paginator import Page, Paginator
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from shortener.utils.messages import SHORT_URL_MESSAGES
from url_shortener.utils.concurrency import run_together

# The stubs make Paginator generic; the real class can't take [Any].
if TYPE_CHECKING:
    BasePaginator = Paginator[Any]
else:
    BasePaginator = Paginator


class CountWithRowsPaginator(BasePaginator):
    """The total and the page rows load together; the number is checked after."""

    def page(self, number: Any) -> "Page[Any]":
        """Not a number or below 1 → Django's own errors, before any query."""
        try:
            bottom = (int(number) - 1) * self.per_page
        except (TypeError, ValueError):
            return super().page(number)
        if bottom < 0:
            return super().page(number)
        _, rows = run_together(
            lambda: self.count,
            lambda: list(self.object_list[bottom : bottom + self.per_page]),
        )
        return Page(rows, self.validate_number(number), self)


class ShortURLPagination(PageNumberPagination):
    """``{"message", "count", "next", "previous", "results"}``, 20 per page."""

    django_paginator_class = CountWithRowsPaginator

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
