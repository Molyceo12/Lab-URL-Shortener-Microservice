"""``POST /preview/``: a URL's title, description and favicon."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from preview_app.serializers import (
    ErrorSerializer,
    PreviewRequestSerializer,
    PreviewResponseSerializer,
)
from preview_app.services import fetch_preview
from short_url_preview.network.service_auth import ServiceJWTAuthentication


@extend_schema(
    request=PreviewRequestSerializer,
    responses={
        200: PreviewResponseSerializer,
        400: OpenApiResponse(description="Bad URL, or a local or private address."),
        401: OpenApiResponse(
            ErrorSerializer, description="Missing or invalid service token."
        ),
        415: ErrorSerializer,
        502: ErrorSerializer,
        503: OpenApiResponse(
            ErrorSerializer, description="The domain keeps failing; try later."
        ),
    },
)
@api_view(["POST"])
@authentication_classes([ServiceJWTAuthentication])
@permission_classes([IsAuthenticated])
def preview(request: Request) -> Response:
    """``{"url"}`` → ``{"title", "description", "favicon"}``; trusted services only."""
    serializer = PreviewRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = fetch_preview(serializer.validated_data["url"])
    return Response(PreviewResponseSerializer(data).data)
