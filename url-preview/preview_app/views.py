"""``POST /preview/``: a URL's title, description and favicon."""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from preview_app.serializers import PreviewRequestSerializer, PreviewResponseSerializer
from preview_app.services import fetch_preview


@api_view(["POST"])
def preview(request: Request) -> Response:
    """``{"url"}`` → ``{"title", "description", "favicon"}``."""
    serializer = PreviewRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = fetch_preview(serializer.validated_data["url"])
    return Response(PreviewResponseSerializer(data).data)
