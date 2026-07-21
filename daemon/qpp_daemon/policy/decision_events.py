"""Policy decision events for audit and reporting (v1.7)."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from daemon.qpp_daemon.policy.engine import PolicyDecisionEvent


class PolicyDecisionLog:
    """Persistent audit log for policy decisions."""
    def __init__(self):
        self.events: list[PolicyDecisionEvent] = []

    def record(self, event: PolicyDecisionEvent) -> None:
        self.events.append(event)

    def get_events_for_run(self, run_id: str) -> list[dict]:
        results = []
        for event in self.events:
            details = event.details or {}
            if details.get("run_id") == run_id or (run_id == "" and event.details.get("run_id") is None):
                results.append(event.to_dict())
        return results

    def to_dict(self) -> list[dict]:
        return [e.to_dict() for e in self.events]
