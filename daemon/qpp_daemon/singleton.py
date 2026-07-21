"""Daemon singleton lock using a file-based lock."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path

LOCK_FILE = Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"


class SingletonLock:
    def __init__(self, lock_path: Path = LOCK_FILE):
        self.lock_path = lock_path
        self.fd: int | None = None

    def acquire(self) -> bool:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Write PID for visibility
            os.ftruncate(self.fd, 0)
            os.write(self.fd, str(os.getpid()).encode())
            return True
        except BlockingIOError:
            return False

    def release(self) -> None:
        if self.fd is not None:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
                os.close(self.fd)
            except Exception:
                pass
            self.fd = None
