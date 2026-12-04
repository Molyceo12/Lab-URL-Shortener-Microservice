"""Swagger parameters shared by the views."""

from drf_spectacular.utils import OpenApiParameter

# The path slot is named short_code, but the lookup also matches a custom alias.
CODE_OR_ALIAS = OpenApiParameter(
    "short_code", str, OpenApiParameter.PATH, description="Short code or custom alias."
)
