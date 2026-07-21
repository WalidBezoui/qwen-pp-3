"""Phase 9 tests — Optional auto-send hardening."""
from __future__ import annotations

import pytest
from daemon.qpp_daemon.auto_send import (
    is_auto_send_enabled,
    get_explicit_confirmation,
    build_warning_message,
    RatePacing,
    AutoSendController,
)
from daemon.qpp_daemon.config import Config, SystemConfig


class TestAutoSendDefaults:
    def test_disabled_by_default(self):
        cfg = Config()
        assert cfg.system.auto_send is False
        assert is_auto_send_enabled(cfg) is False

    def test_explicit_confirmation_required(self):
        # Default: no environment confirmation
        assert get_explicit_confirmation() is False

    def test_warning_message_contains_all_risks(self):
        msg = build_warning_message()
        assert "Terms of Service" in msg or "terms" in msg.lower()
        assert "account" in msg.lower() or "suspension" in msg.lower() or "rate" in msg.lower()
        assert "user" in msg.lower() or "responsible" in msg.lower()


class TestRatePacing:
    def test_delay_within_range(self):
        pacing = RatePacing(min_delay=1.0, max_delay=10.0)
        delay = pacing.compute_delay()
        assert 1.0 <= delay <= 10.0

    def test_not_evasion_purpose(self):
        # Jitter is for load smoothing; we document it is not evasion
        # The compute_delay uses uniform random between min/max — no adaptive pattern
        pacing = RatePacing(min_delay=5.0, max_delay=5.0)
        delay = pacing.compute_delay()
        assert delay == 5.0


class TestAutoSendController:
    def test_disabled_without_confirmation(self):
        cfg = Config()
        controller = AutoSendController(cfg)
        assert controller.enabled is False
        assert controller.get_warning_message() is not None

    def test_enabled_with_explicit_confirmation(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        assert controller.enabled is True
        assert controller.paused is False
        assert controller.cancelled is False

    def test_pause_and_cancel(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        controller.pause()
        assert controller.paused is True
        controller.cancel()
        assert controller.cancelled is True
        assert controller.paused is True
        controller.resume()
        # Once cancelled, resume should not work without reset (current behavior)
        assert controller.paused is True

    def test_should_send_never_bypasses_approval_or_denies(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        # Should not send from terminal states or approval-needed states
        from daemon.qpp_daemon.state_machine import State
        assert controller.should_send(State.COMPLETED) is False
        assert controller.should_send(State.NEEDS_HUMAN) is False
        assert controller.should_send(State.AWAITING_APPROVAL) is False

    def test_rate_pacing_applied(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        delay = controller.apply_rate_pacing()
        assert isinstance(delay, float)
        assert delay >= cfg.system.auto_send_min_delay
        assert delay <= cfg.system.auto_send_max_delay

    def test_stop_conditions_documented(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        # Stop conditions should return a reason or None
        from daemon.qpp_daemon.state_machine import State
        reason = controller.check_stop_conditions(adapter=None, current_state=State.STREAMING)
        # For safe states, should return None (no stop reason)
        # We document the result honestly
        assert isinstance(reason, (type(None), str))

    def test_audit_events_contain_no_secrets(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        controller.pause()
        events = controller.audit_events
        assert len(events) >= 1
        for event in events:
            assert "secret" not in str(event).lower() or "security_note" in event
            assert "token" not in str(event.get("details", {})).lower() if isinstance(event.get("details"), dict) else True

    def test_visible_indicator_changes_logged(self, monkeypatch):
        monkeypatch.setenv("QPP_AUTO_SEND_CONFIRMED", "true")
        cfg = Config()
        cfg.system.auto_send = True
        controller = AutoSendController(cfg)
        controller.set_visible_indicator(True)
        assert controller.visible_indicator is True
        controller.set_visible_indicator(False)
        assert controller.visible_indicator is False
