"""Memory forgetting rules."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from daemon.qpp_daemon.memory.model import MEMORY_DB_PATH, init_memory_db
from daemon.qpp_daemon.memory.secret_scan import contains_secrets


def apply_forgetting():
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    now = datetime.utcnow()
    # Secret detected -> delete immediately
    rows = conn.execute("SELECT id, content FROM memory_entries").fetchall()
    for row_id, content in rows:
        if content and contains_secrets(content):
            conn.execute("DELETE FROM memory_entries WHERE id = ?", (row_id,))
    # Confidence < 0.3 -> archive (delete for simplicity)
    conn.execute("DELETE FROM memory_entries WHERE confidence < 0.3")
    # Unused for > 90 days -> downgrade (set confidence lower)
    # For simplicity, delete entries with last_used_at older than 90 days
    cutoff = (now - timedelta(days=90)).isoformat()
    conn.execute("DELETE FROM memory_entries WHERE last_used_at < ?", (cutoff,))
    # User rejected -> delete (we don't have a rejected flag in schema; relying on external event to delete)
    conn.commit()
    conn.close()
