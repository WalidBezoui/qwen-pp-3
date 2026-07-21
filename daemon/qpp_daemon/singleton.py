"""Daemon singleton lock using a file-based lock (cross-platform)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

if sys.platform == 'win32':
    import msvcrt
else:
    import fcntl


DEFAULT_LOCK_PATH = Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"


class SingletonLock:
    def __init__(self, lock_path: Path | None = None) -> None:
        self.lock_path = lock_path or DEFAULT_LOCK_PATH
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock_file = None

    def acquire(self) -> bool:
        """Try to acquire the singleton lock. Returns True if acquired, False otherwise."""
        try:
            self._lock_file = open(self.lock_path, 'w')
            if sys.platform == 'win32':
                msvcrt.locking(self._lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._lock_file.write(str(os.getpid()))
            self._lock_file.flush()
            return True
        except (IOError, OSError):
            if self._lock_file:
                self._lock_file.close()
                self._lock_file = None
            return False

    def release(self) -> None:
        """Release the singleton lock."""
        if self._lock_file:
            try:
                if sys.platform == 'win32':
                    msvcrt.locking(self._lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            except (IOError, OSError):
                pass
            finally:
                self._lock_file.close()
                self._lock_file = None
                try:
                    self.lock_path.unlink(missing_ok=True)
                except Exception:
                    pass