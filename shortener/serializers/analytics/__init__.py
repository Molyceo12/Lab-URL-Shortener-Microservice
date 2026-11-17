"""Serializers for click numbers."""

from shortener.serializers.analytics.analytics import AnalyticsSerializer
from shortener.serializers.analytics.country import CountryClicksSerializer
from shortener.serializers.analytics.day import DayClicksSerializer

__all__ = ["AnalyticsSerializer", "CountryClicksSerializer", "DayClicksSerializer"]
