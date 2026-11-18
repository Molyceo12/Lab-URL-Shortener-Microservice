"""Mixins the short URL views inherit, one per file."""

from shortener.utils.mixins.action import ActionMixin
from shortener.utils.mixins.code_or_alias import CodeOrAliasMixin
from shortener.utils.mixins.resubmit import ResubmitMixin

__all__ = ["ActionMixin", "CodeOrAliasMixin", "ResubmitMixin"]
