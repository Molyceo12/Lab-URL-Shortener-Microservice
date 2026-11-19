"""Turn a visitor's IP into a country and city with the MaxMind GeoLite2 file."""

from functools import cache

from django.conf import settings
from django.contrib.gis.geoip2 import GeoIP2, GeoIP2Exception
from geoip2.errors import AddressNotFoundError


@cache
def _reader() -> GeoIP2:
    """Open the GeoLite2 files once per process, not on every click."""
    return GeoIP2(settings.GEOIP_PATH)


def locate(ip: str | None) -> tuple[str | None, str | None]:
    """``("Rwanda", "Kigali")``; ``(None, None)`` without the file or for a local IP."""
    if not ip or not settings.GEOIP_PATH:
        return None, None
    try:
        place = _reader().city(ip)
    except (AddressNotFoundError, GeoIP2Exception, ValueError):
        return None, None
    return place["country_name"], place["city"]
