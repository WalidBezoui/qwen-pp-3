"""Storage directory setup with restrictive permissions."""
from __future__ import annotations

import os
import stat
from pathlib import Path

DEFAULT_STORAGE_DIR = Path.home() / ".qwen-pp"

DIRECTORIES = [
    DEFAULT_STORAGE_DIR,
    DEFAULT_STORAGE_DIR / "db",
    DEFAULT_STORAGE_DIR / "runs",
    DEFAULT_STORAGE_DIR / "artifacts",
    DEFAULT_STORAGE_DIR / "logs",
    DEFAULT_STORAGE_DIR / "runtime",
]


def create_storage_dirs() -> None:
    for d in DIRECTORIES:
        d.mkdir(parents=True, exist_ok=True)
        # Restrictive permissions: user only
        os.chmod(str(d), stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)


def write_runtime_token(token_path: Path, token: str) -> None:
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(token, encoding="utf-8")
    os.chmod(str(token_path), stat.S_IRUSR | stat.S_IWUSR)
