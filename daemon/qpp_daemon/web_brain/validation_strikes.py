"""Task-turn validation and strike counter."""
from __future__ import annotations

from daemon.qpp_daemon.config import load_config


class ValidationStrikeCounter:
    def __init__(self, max_strikes: int = 2):
        self.max_strikes = max_strikes
        self.strikes = 0
        self.reformat_sent = False

    def record_invalid_turn(self) -> bool:
        self.strikes += 1
        if self.strikes >= self.max_strikes:
            return False  # Should move to NEEDS_HUMAN
        return True  # Should send reformat request

    def is_first_failure(self) -> bool:
        return self.strikes == 1

    def is_second_failure(self) -> bool:
        return self.strikes >= 2

    def reset(self) -> None:
        self.strikes = 0
        self.reformat_sent = False
