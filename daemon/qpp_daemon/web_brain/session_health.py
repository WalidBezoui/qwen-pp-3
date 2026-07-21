"""Session health detection for Qwen web session."""
from __future__ import annotations

from enum import Enum


class SessionHealth(str, Enum):
    OK = "OK"
    NEEDS_LOGIN = "needs_login"
    CHALLENGE_DETECTED = "challenge_detected"
    RATE_LIMITED_SUSPECTED = "rate_limited_suspected"
    DOM_BROKEN = "DOM_broken"


def detect_health(adapter) -> SessionHealth:
    # Check login wall
    if adapter.findLoginWall():
        return SessionHealth.NEEDS_LOGIN
    # Check challenge banner
    if adapter.findChallengeBanner():
        return SessionHealth.CHALLENGE_DETECTED
    # Check rate limit suspicion (repeated error messages in text)
    response_text = adapter.readResponseText()
    if response_text and ("rate limit" in response_text.lower() or "too many requests" in response_text.lower()):
        return SessionHealth.RATE_LIMITED_SUSPECTED
    # Check DOM broken (textarea missing when expected)
    if adapter.findTextarea() is None and adapter.readResponseText() == "":
        return SessionHealth.DOM_BROKEN
    return SessionHealth.OK
