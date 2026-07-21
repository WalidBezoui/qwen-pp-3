"""Provider registry — single source of truth daemon side."""
from __future__ import annotations

from typing import Dict, List, Optional
from .base import BrainProvider
from .qwen import QwenProvider
from .deepseek import DeepSeekProvider


_providers: Dict[str, BrainProvider] = {}
_registered = False


def _ensure_registered():
    global _registered, _providers
    if _registered:
        return
    qwen = QwenProvider()
    deepseek = DeepSeekProvider()
    _providers = {
        qwen.id: qwen,
        deepseek.id: deepseek,
    }
    _registered = True


def list_providers() -> List[BrainProvider]:
    _ensure_registered()
    return list(_providers.values())


def get_provider(provider_id: str) -> BrainProvider:
    _ensure_registered()
    pid = (provider_id or "qwen").strip().lower()
    if pid in _providers:
        return _providers[pid]
    # Fallback to qwen for backward compat
    return _providers["qwen"]


def detect_from_origin(url: str) -> BrainProvider:
    _ensure_registered()
    if not url:
        return _providers["qwen"]
    lower = url.lower()
    # DeepSeek check first (more specific)
    if "chat.deepseek.com" in lower or "www.chat.deepseek.com" in lower:
        return _providers["deepseek"]
    if "deepseek.com" in lower:
        return _providers["deepseek"]
    if "chat.qwen.ai" in lower or "qwen.ai" in lower:
        return _providers["qwen"]
    # Default
    return _providers["qwen"]


def get_supported_ids() -> List[str]:
    _ensure_registered()
    return list(_providers.keys())


def get_match_patterns() -> List[str]:
    _ensure_registered()
    patterns: List[str] = []
    for p in _providers.values():
        patterns.extend(p.match_patterns)
    return patterns


def is_supported(provider_id: str) -> bool:
    _ensure_registered()
    return (provider_id or "").lower() in _providers
