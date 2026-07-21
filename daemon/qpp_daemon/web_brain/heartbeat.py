"""Heartbeat mechanism: bound tab tracking, loss detection, transition rules."""
from __future__ import annotations

import time
from typing import Optional

from daemon.qpp_daemon.state_machine import State, get_next_state_from_heartbeat_loss


class HeartbeatTracker:
    def __init__(self, interval_seconds: int = 10, timeout_seconds: int = 30):
        self.interval = interval_seconds
        self.timeout = timeout_seconds
        self.last_heartbeat = time.time()
        self.bound_tab_id: Optional[int] = None
        self.run_id: Optional[str] = None

    def register_tab(self, tab_id: int, run_id: str) -> None:
        self.bound_tab_id = tab_id
        self.run_id = run_id
        self.last_heartbeat = time.time()

    def receive_heartbeat(self) -> None:
        self.last_heartbeat = time.time()

    def has_lost_heartbeat(self) -> bool:
        return (time.time() - self.last_heartbeat) > self.timeout

    def get_transition_on_loss(self, current_state: State) -> State:
        return get_next_state_from_heartbeat_loss(current_state)
