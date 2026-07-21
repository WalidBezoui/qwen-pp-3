"""Content-addressed artifact storage with SQLite metadata."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from daemon.qpp_daemon.repo_intel.patch_engine import get_workspace_path


def get_db_path() -> Path:
    workspace = get_workspace_path()
    artifacts_dir = workspace / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    return artifacts_dir / "store.db"


def init_db():
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS artifacts ("
        "hash TEXT PRIMARY KEY, content BLOB, metadata TEXT)"
    )
    conn.commit()
    conn.close()


def store_artifact(content: bytes, metadata: dict) -> str:
    init_db()
    h = hashlib.sha256(content).hexdigest()
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT OR IGNORE INTO artifacts (hash, content, metadata) VALUES (?, ?, ?)",
        (h, content, str(metadata)),
    )
    conn.commit()
    conn.close()
    return h


def get_artifact(h: str) -> bytes | None:
    db_path = get_db_path()
    if not db_path.exists():
        return None
    conn = sqlite3.connect(str(db_path))
    row = conn.execute("SELECT content FROM artifacts WHERE hash = ?", (h,)).fetchone()
    conn.close()
    if row is None:
        return None
    return row[0]
