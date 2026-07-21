"""Session health detection for QPP multi-brain (Qwen + DeepSeek)."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from qpp_daemon.web_brain.providers import get_provider


class SessionHealth(str, Enum):
    OK = "OK"
    NEEDS_LOGIN = "needs_login"
    CHALLENGE_DETECTED = "challenge_detected"
    RATE_LIMITED_SUSPECTED = "rate_limited_suspected"
    DOM_BROKEN = "DOM_broken"
    PROVIDER_MISMATCH = "provider_mismatch"


def detect_health(adapter, provider_id: Optional[str] = None) -> SessionHealth:
    provider = get_provider(provider_id or "qwen")
    try:
        if adapter.findLoginWall():
            return SessionHealth.NEEDS_LOGIN
    except Exception:
        pass
    try:
        if adapter.findChallengeBanner():
            return SessionHealth.CHALLENGE_DETECTED
    except Exception:
        pass
    try:
        response_text = adapter.readResponseText() or ""
        lower = response_text.lower()
        phrases = []
        phrases.extend(provider.health_phrases.rate_limit or [])
        phrases.extend(provider.health_phrases.server_busy or [])
        if not phrases:
            phrases = ["rate limit", "too many requests", "server busy", "try again later"]
        for phrase in phrases:
            if phrase.lower() in lower:
                return SessionHealth.RATE_LIMITED_SUSPECTED
    except Exception:
        pass
    try:
        if adapter.findTextarea() is None and adapter.readResponseText() == "":
            return SessionHealth.DOM_BROKEN
    except Exception:
        pass
    return SessionHealth.OK


def detect_health_from_text(text: str, provider_id: Optional[str] = None) -> SessionHealth:
    provider = get_provider(provider_id or "qwen")
    lower = (text or "").lower()
    for p in provider.health_phrases.login:
        if p.lower() in lower and len(lower) < 500:
            return SessionHealth.NEEDS_LOGIN
    for p in provider.health_phrases.rate_limit + provider.health_phrases.server_busy:
        if p.lower() in lower:
            return SessionHealth.RATE_LIMITED_SUSPECTED
    return SessionHealth.OK
