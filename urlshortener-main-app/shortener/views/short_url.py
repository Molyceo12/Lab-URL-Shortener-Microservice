"""``/api/v1/urls/``: list and create; ``/api/v1/urls/<short_code>/``: one URL."""

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from shortener.filters.short_url import ORDERINGS, STATUS_QUERIES, ShortURLFilter
from shortener.models import ShortURL
from shortener.permissions import IsOwner
from shortener.serializers import (
    ShortURLDetailSerializer,
    ShortURLSerializer,
)
from shortener.utils.mixins import ActionMixin, CodeOrAliasMixin, ResubmitMixin
from shortener.utils.pagination import ShortURLPagination
from shortener.utils.parameters import CODE_OR_ALIAS
from shortener.utils.serializer_classes import SHORT_URL_SERIALIZERS
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import ScopedMinutesThrottle

ERRORS = {400: ErrorSerializer, 401: ErrorSerializer, 500: ErrorSerializer}
DETAIL_ERRORS = {**ERRORS, 403: ErrorSerializer, 404: ErrorSerializer}
UPDATED = {200: ShortURLDetailSerializer, 409: ErrorSerializer, **DETAIL_ERRORS}


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("status", enum=list(STATUS_QUERIES)),
            OpenApiParameter("ordering", enum=ORDERINGS),
            OpenApiParameter("tag", description="Only URLs with this tag."),
        ],
        responses={200: ShortURLSerializer(many=True), **ERRORS},
    ),
    create=extend_schema(
        responses={
            201: ShortURLSerializer,
            200: ShortURLSerializer,
            403: ErrorSerializer,
            409: ErrorSerializer,
            **ERRORS,
        }
    ),
    retrieve=extend_schema(
        parameters=[CODE_OR_ALIAS],
        responses={200: ShortURLDetailSerializer, **DETAIL_ERRORS},
    ),
    update=extend_schema(parameters=[CODE_OR_ALIAS], responses=UPDATED),
    partial_update=extend_schema(parameters=[CODE_OR_ALIAS], responses=UPDATED),
    destroy=extend_schema(
        parameters=[CODE_OR_ALIAS],
        responses={
            204: OpenApiResponse(description="Short URL deleted; no body."),
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    ),
)
class ShortURLViewSet(
    ResubmitMixin,
    CodeOrAliasMixin,
    ActionMixin,
    viewsets.ModelViewSet,  # type: ignore[type-arg]
):  # pylint: disable=too-many-ancestors
    """List your URLs (20 per page) and create one; show, change or delete only
    your own, by code or alias."""

    permission_classes = [IsAuthenticated, IsOwner]
    queryset = ShortURL.objects.all()
    serializer_class = ShortURLSerializer
    serializer_classes = SHORT_URL_SERIALIZERS
    filter_backends = [ShortURLFilter]
    pagination_class = ShortURLPagination
    lookup_field = "short_code"
    throttle_scope = "urls"
    throttle_classes = [ScopedMinutesThrottle]
