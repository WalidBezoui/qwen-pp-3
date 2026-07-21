"""Graceful shutdown handler."""
from __future__ import annotations

import signal
import sys
import threading

_shutdown_requested = False
_shutdown_lock = threading.Lock()


def request_shutdown() -> None:
    global _shutdown_requested
    with _shutdown_lock:
        _shutdown_requested = True


def is_shutdown_requested() -> bool:
    with _shutdown_lock:
        return _shutdown_requested


def install_handlers() -> None:
    def _handler(signum: int, frame) -> None:
        request_shutdown()
    signal.signal(signal.SIGTERM, _handler)
    signal.signal(signal.SIGINT, _handler)
