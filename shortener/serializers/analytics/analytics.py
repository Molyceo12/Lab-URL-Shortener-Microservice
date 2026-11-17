"""Click numbers of one short URL."""

from typing import Any

from rest_framework import serializers

from shortener.serializers.analytics.country import CountryClicksSerializer
from shortener.serializers.analytics.day import DayClicksSerializer
from shortener.serializers.analytics.referrer import ReferrerClicksSerializer
from shortener.services.analytics import url_analytics


class AnalyticsSerializer(
    serializers.Serializer[Any]
):  # pylint: disable=abstract-method
    """Clicks of one URL: total, per day (oldest first), per country, top referrers."""

    short_code = serializers.CharField()
    total_clicks = serializers.IntegerField()
    clicks_per_day = DayClicksSerializer(many=True)
    clicks_by_country = CountryClicksSerializer(many=True)
    top_referrers = ReferrerClicksSerializer(many=True)

    def to_representation(self, instance: Any) -> Any:
        """The view gives a ``ShortURL``; show its counted clicks."""
        return super().to_representation(url_analytics(instance))
