"""Querysets for the URL list (``?status=``, ``?ordering=``) and for one URL."""

from typing import Any

from django.db.models import Count
from rest_framework.exceptions import ValidationError
from rest_framework.filters import BaseFilterBackend
from rest_framework.request import Request

# ?status= picks one of the custom queries on ShortURLQuerySet.
STATUS_QUERIES = {"active": "active_urls", "expired": "expired_urls"}
ORDERINGS = ["popular"]


class ShortURLFilter(BaseFilterBackend):
    """Owners and tags load in two queries (no N+1).

    The list takes ``?status=`` and ``?ordering=``; one URL gets its click total
    counted by the database.
    """

    def filter_queryset(self, request: Request, queryset: Any, view: Any) -> Any:
        """Apply ``?status=active|expired`` and ``?ordering=popular``; else 400."""
        queryset = queryset.select_related("owner").prefetch_related("tags")
        if view.action != "list":
            return queryset.annotate(total_clicks=Count("clicks"))
        params = request.query_params
        status = params.get("status")
        if status is not None:
            if status not in STATUS_QUERIES:
                raise ValidationError({"status": ["Use active or expired."]})
            queryset = getattr(queryset, STATUS_QUERIES[status])()
        ordering = params.get("ordering")
        if ordering is not None:
            if ordering not in ORDERINGS:
                raise ValidationError({"ordering": ["Use popular."]})
            queryset = queryset.popular_urls()
        return queryset
