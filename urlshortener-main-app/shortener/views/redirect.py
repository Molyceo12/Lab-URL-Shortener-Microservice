"""``GET /<short_code>/``: send the visitor to the original URL."""

from django.http import HttpResponseRedirect
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import Throttled
from rest_framework.permissions import AllowAny
from rest_framework.request import Request

from shortener.services.redirect import shorturl_redirect
from shortener.utils.parameters import CODE_OR_ALIAS
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import ScopedMinutesThrottle


@extend_schema(
    parameters=[CODE_OR_ALIAS],
    responses={
        302: OpenApiResponse(description="Redirect to the original URL."),
        404: ErrorSerializer,
        410: ErrorSerializer,
        500: ErrorSerializer,
    },
)
@api_view(["GET"])
@permission_classes([AllowAny])
def redirect_to_original(request: Request, short_code: str) -> HttpResponseRedirect:
    """302 to the saved URL (temporary, so later clicks still reach us)."""
    throttle = ScopedMinutesThrottle()
    throttle.throttle_scope = "redirect"
    if not throttle.allow_request(request, redirect_to_original):
        raise Throttled(throttle.wait())
    return HttpResponseRedirect(shorturl_redirect(short_code, request))
