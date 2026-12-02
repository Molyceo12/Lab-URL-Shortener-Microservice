"""Where each internal service lives, and the paths of the endpoints we call.

Base URLs come from settings (``.env``), so changing a host or port needs no code
change; inside Docker the host is the service name, e.g. ``http://preview:8001``.
"""

from django.conf import settings

PREVIEW_METADATA_PATH = "/api/v1/preview/"


def service_url(name: str, path: str = "") -> str:
    """The full URL of ``path`` on service ``name``."""
    bases: dict[str, str] = {"preview": settings.PREVIEW_SERVICE_URL}
    return bases[name].rstrip("/") + path
