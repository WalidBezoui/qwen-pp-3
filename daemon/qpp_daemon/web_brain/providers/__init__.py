"""Providers package facade."""
from .base import BrainProvider, SelectorSet, PromptQuirks, HealthPhrases
from .registry import (
    list_providers,
    get_provider,
    detect_from_origin,
    get_supported_ids,
    get_match_patterns,
    is_supported,
)

__all__ = [
    "BrainProvider",
    "SelectorSet",
    "PromptQuirks",
    "HealthPhrases",
    "list_providers",
    "get_provider",
    "detect_from_origin",
    "get_supported_ids",
    "get_match_patterns",
    "is_supported",
]
