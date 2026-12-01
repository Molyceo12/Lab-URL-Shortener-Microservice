"""Serializer for each short URL API action; the rest use the default one."""

from shortener.serializers import ShortURLDetailSerializer

SHORT_URL_SERIALIZERS = {
    "retrieve": ShortURLDetailSerializer,
    "update": ShortURLDetailSerializer,
    "partial_update": ShortURLDetailSerializer,
}
