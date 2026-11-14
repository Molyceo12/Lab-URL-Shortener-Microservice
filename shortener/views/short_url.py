"""``/api/v1/urls/``: list and create; ``/api/v1/urls/<short_code>/``: one URL."""

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import viewsets

from shortener.filters.short_url import ORDERINGS, STATUS_QUERIES, ShortURLFilter
from shortener.models import ShortURL
from shortener.serializers import (
    ShortURLCreatedSerializer,
    ShortURLDetailSerializer,
    ShortURLSerializer,
)
from shortener.utils.messages import SHORT_URL_MESSAGES
from shortener.utils.mixins import ActionMixin
from shortener.utils.serializer_classes import SHORT_URL_SERIALIZERS
from url_shortener.exceptions import ErrorSerializer

ERRORS = {400: ErrorSerializer, 500: ErrorSerializer}
DETAIL_ERRORS = {**ERRORS, 404: ErrorSerializer}
UPDATED = {200: ShortURLDetailSerializer, 409: ErrorSerializer, **DETAIL_ERRORS}


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("owner", int, required=True),
            OpenApiParameter("status", enum=list(STATUS_QUERIES)),
            OpenApiParameter("ordering", enum=ORDERINGS),
        ],
        responses={200: ShortURLSerializer(many=True), **ERRORS},
    ),
    create=extend_schema(
        responses={201: ShortURLCreatedSerializer, 409: ErrorSerializer, **ERRORS}
    ),
    retrieve=extend_schema(responses={200: ShortURLDetailSerializer, **DETAIL_ERRORS}),
    update=extend_schema(responses=UPDATED),
    partial_update=extend_schema(responses=UPDATED),
    destroy=extend_schema(
        responses={
            204: OpenApiResponse(description="Short URL deleted; no body."),
            404: ErrorSerializer,
        }
    ),
)
class ShortURLViewSet(
    ActionMixin, viewsets.ModelViewSet  # type: ignore[type-arg]
):  # pylint: disable=too-many-ancestors
    """List (20 per page) and create short URLs; show, change or delete one by code."""

    queryset = ShortURL.objects.all()
    serializer_class = ShortURLSerializer
    serializer_classes = SHORT_URL_SERIALIZERS
    filter_backends = [ShortURLFilter]
    action_messages = SHORT_URL_MESSAGES
    lookup_field = "short_code"
