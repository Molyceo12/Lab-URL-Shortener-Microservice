"""One short URL with its click totals."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from shortener.models import ShortURL
from shortener.serializers.schema import CountryClicksSerializer
from shortener.serializers.short_url import ShortURLSerializer


class ShortURLDetailSerializer(ShortURLSerializer):
    """One URL, plus click totals counted by the database (``annotate``)."""

    # The owner is set once, on create; PUT and PATCH can't change it.
    owner = serializers.PrimaryKeyRelatedField(read_only=True)
    total_clicks = serializers.IntegerField(read_only=True)
    clicks_by_country = serializers.SerializerMethodField()

    class Meta(ShortURLSerializer.Meta):
        """Same fields plus the click totals."""

        fields = [*ShortURLSerializer.Meta.fields, "total_clicks", "clicks_by_country"]

    @extend_schema_field(CountryClicksSerializer(many=True))
    def get_clicks_by_country(self, url: ShortURL) -> list[dict[str, Any]]:
        """``[{"country": "Rwanda", "total": 3}, ...]``, most clicks first."""
        return url.clicks_by_country()
