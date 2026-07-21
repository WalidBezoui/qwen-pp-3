"""Auto-send hardening for QPP v1.8 multi-brain — Phase 9 + DeepSeek.

Safety rules:
- Disabled by default; requires explicit user confirmation via settings/update or environment.
- Per-provider opt-in required: QPP_AUTO_SEND_CONFIRMED_<PROVIDER> or global QPP_AUTO_SEND_CONFIRMED.
- Never bypasses approvals, firewall, or policy denies.
- Rate pacing uses randomized jitter (not for evasion, for load smoothing).
- Provider-aware: DeepSeek gets wider jitter due to stricter limits.
- Automatic stop conditions protect account and session integrity.
- Audit events logged for every auto-send attempt, stop, and cancellation.
"""
from __future__ import annotations

import time
import random
import logging
from typing import Optional
from datetime import datetime

from qpp_daemon.config import Config, load_config
from qpp_daemon.state_machine import State, is_terminal
from qpp_daemon.web_brain.session_health import SessionHealth, detect_health

logger = logging.getLogger(__name__)


def is_auto_send_enabled(config: Optional[Config] = None) -> bool:
    cfg = config or load_config()
    return cfg.system.auto_send is True


def get_explicit_confirmation(provider: str = "qwen") -> bool:
    import os
    provider = (provider or "qwen").lower()
    per_provider_key = f"QPP_AUTO_SEND_CONFIRMED_{provider.upper()}"
    if os.environ.get(per_provider_key, "").lower() in ("true", "1", "yes"):
        return True
    return os.environ.get("QPP_AUTO_SEND_CONFIRMED", "").lower() in ("true", "1", "yes")


def build_warning_message(provider: str = "qwen") -> str:
    prov = (provider or "qwen")
    tos_map = {
        "qwen": "https://chat.qwen.ai/tos",
        "deepseek": "https://www.deepseek.com/terms",
    }
    tos_url = tos_map.get(prov, tos_map["qwen"])
    return (
        f"WARNING: Auto-send is an experimental feature for provider {prov}.\n"
        f"- Automated sending may violate {prov} Terms of Service ({tos_url}).\n"
        "- There is a risk of account suspension or rate limits.\n"
        "- Rate limits may trigger unexpectedly; server busy / high traffic warnings are provider-specific.\n"
        "- DeepSeek observed stricter limits — wider jitter applied.\n"
        "- The user is fully responsible for any consequences.\n"
        "- Auto-send is disabled by default and must be explicitly enabled per provider with full awareness of risks.\n"
        f"- Confirm via QPP_AUTO_SEND_CONFIRMED_{prov.upper()}=true or global QPP_AUTO_SEND_CONFIRMED=true"
    )


class RatePacing:
    def __init__(self, min_delay: float = 5.0, max_delay: float = 60.0):
        self.min_delay = min_delay
        self.max_delay = max_delay

    def compute_delay(self) -> float:
        return random.uniform(self.min_delay, self.max_delay)


class AutoSendController:
    def __init__(self, config: Optional[Config] = None, provider_id: str = "qwen"):
        self.config = config or load_config()
        self.provider_id = (provider_id or self.config.brain.default or "qwen").lower()
        self.enabled = is_auto_send_enabled(self.config) and get_explicit_confirmation(self.provider_id)
        try:
            from qpp_daemon.web_brain.providers import get_provider
            prov_obj = get_provider(self.provider_id)
            min_d = prov_obj.auto_send_defaults.get("min_delay", 5.0)
            max_d = prov_obj.auto_send_defaults.get("max_delay", 60.0)
        except Exception:
            min_d = self.config.system.auto_send_min_delay if hasattr(self.config.system, "auto_send_min_delay") else 5.0
            max_d = self.config.system.auto_send_max_delay if hasattr(self.config.system, "auto_send_max_delay") else 60.0
        self.pacing = RatePacing(min_delay=min_d, max_delay=max_d)
        self.audit_events: list[dict] = []
        self.paused = False
        self.cancelled = False
        self.visible_indicator = False
        self.last_send_time: Optional[float] = None

    def should_send(self, current_state: State, adapter=None) -> bool:
        if not self.enabled:
            return False
        if self.paused or self.cancelled:
            return False
        if self.config.system.auto_send is False:
            return False
        if is_terminal(current_state):
            return False
        stop = self.check_stop_conditions(adapter, current_state)
        if stop:
            self.log_event("auto_stop", {"reason": stop, "state": str(current_state), "provider": self.provider_id})
            return False
        if self.last_send_time is not None:
            delay = self.pacing.compute_delay()
            elapsed = time.time() - self.last_send_time
            if elapsed < delay:
                return False
        return True

    def check_stop_conditions(self, adapter=None, current_state: State = State.RELAY_WAITING) -> Optional[str]:
        reasons: list[str] = []
        if adapter is not None:
            try:
                health = detect_health(adapter, provider_id=self.provider_id)
                if health == SessionHealth.CHALLENGE_DETECTED:
                    reasons.append("challenge_detected")
                elif health == SessionHealth.NEEDS_LOGIN:
                    reasons.append("login_wall")
                elif health == SessionHealth.RATE_LIMITED_SUSPECTED:
                    reasons.append(f"suspected_rate_limit_{self.provider_id}")
                elif health == SessionHealth.DOM_BROKEN:
                    reasons.append("dom_contract_failure")
                elif health == SessionHealth.PROVIDER_MISMATCH:
                    reasons.append("provider_mismatch")
            except Exception:
                pass
        if current_state in (State.AWAITING_APPROVAL, State.NEEDS_HUMAN, State.FAILED):
            reasons.append("approval_timeout_or_needs_human")
        if adapter is not None:
            try:
                response_text = adapter.readResponseText()
                if response_text and ("repeated" in response_text.lower() or "loop" in response_text.lower() or "guard" in response_text.lower()):
                    reasons.append("loop_guard_tripped")
                if response_text and self.provider_id == "deepseek":
                    lower = response_text.lower()
                    if any(p in lower for p in ["server busy", "high traffic", "busy now", "服务器繁忙"]):
                        reasons.append("deepseek_server_busy")
            except Exception:
                pass
        if reasons:
            return "; ".join(reasons)
        return None

    def log_event(self, event_type: str, details: dict) -> None:
        event = {
            "event_type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "provider": self.provider_id,
            "enabled": self.enabled,
            "paused": self.paused,
            "cancelled": self.cancelled,
            "details": details,
            "security_note": "Audit event only; no secrets included.",
        }
        self.audit_events.append(event)
        logger.info("Auto-send audit: %s", event)

    def set_visible_indicator(self, visible: bool) -> None:
        self.visible_indicator = visible
        self.log_event("indicator_changed", {"visible": visible})

    def pause(self) -> None:
        self.paused = True
        self.log_event("paused", {"reason": "manual_pause"})

    def cancel(self) -> None:
        self.cancelled = True
        self.paused = True
        self.log_event("cancelled", {"reason": "manual_cancel"})

    def resume(self) -> None:
        if self.cancelled:
            return
        self.paused = False
        self.log_event("resumed", {"reason": "manual_resume"})

    def get_warning_message(self) -> str:
        return build_warning_message(self.provider_id)

    def apply_rate_pacing(self) -> float:
        return self.pacing.compute_delay()

    def get_provider(self) -> str:
        return self.provider_id
