"""Memory export/import with validation and secret scan."""
from __future__ import annotations

import json

from daemon.qpp_daemon.memory.model import MemoryEntry, init_memory_db, MEMORY_DB_PATH
from daemon.qpp_daemon.memory.store import store
from daemon.qpp_daemon.memory.secret_scan import contains_secrets


def export_memory_json() -> str:
    import sqlite3
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    rows = conn.execute("SELECT * FROM memory_entries").fetchall()
    conn.close()
    entries = []
    for row in rows:
        entries.append({
            "id": row[0],
            "entry_type": row[1],
            "scope": row[2],
            "title": row[3],
            "content": row[4],
            "confidence": row[5],
            "source": row[6],
            "tags": row[7],
            "pinned": bool(row[8]),
            "created_at": row[9],
            "last_used_at": row[10],
            "expires_at": row[11],
            "content_hash": row[12],
        })
    return json.dumps(entries, indent=2)


def import_memory_json(data_str: str) -> int:
    init_memory_db()
    data = json.loads(data_str)
    imported = 0
    for item in data:
        if "content" in item and contains_secrets(str(item.get("content", ""))):
            continue  # Skip secrets
        entry = MemoryEntry(
            id=item.get("id"),
            entry_type=item.get("entry_type", "session_summary"),
            scope=item.get("scope", "global"),
            title=item.get("title", ""),
            content=item.get("content", ""),
            confidence=item.get("confidence", 0.5),
            source=item.get("source", "inferred"),
            tags=item.get("tags", []),
            pinned=item.get("pinned", False),
            created_at=item.get("created_at", ""),
            last_used_at=item.get("last_used_at", ""),
            expires_at=item.get("expires_at", ""),
            content_hash=item.get("content_hash", ""),
        )
        if entry.content:
            store(entry)
            imported += 1
    return imported
