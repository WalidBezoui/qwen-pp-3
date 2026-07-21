"""Memory store: CRUD, deduplication, secret scanning pre-check."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from daemon.qpp_daemon.memory.model import MemoryEntry, MEMORY_DB_PATH, init_memory_db
from daemon.qpp_daemon.memory.secret_scan import contains_secrets


def compute_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def store(entry: MemoryEntry) -> MemoryEntry:
    init_memory_db()
    # Deduplicate by content_hash
    entry.content_hash = compute_content_hash(entry.content)
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    # Check for existing hash
    existing = conn.execute(
        "SELECT id FROM memory_entries WHERE content_hash = ?", (entry.content_hash,)
    ).fetchone()
    if existing:
        # Update last_used_at and confidence (merge behavior)
        conn.execute(
            "UPDATE memory_entries SET last_used_at = ?, confidence = ?, pinned = ?, tags = ?, scope = ?, entry_type = ? WHERE id = ?",
            (entry.last_used_at or entry.created_at, max(entry.confidence, 0.5), int(entry.pinned),
             str(entry.tags), entry.scope, entry.entry_type, existing[0]),
        )
        conn.commit()
        conn.close()
        entry.id = existing[0]
        return entry
    # Secret scanning before storage
    if contains_secrets(entry.content) or contains_secrets(entry.title):
        conn.close()
        raise ValueError("Secret detected in memory entry; storage blocked.")
    conn.execute(
        """INSERT INTO memory_entries
        (entry_type, scope, title, content, confidence, source, tags, pinned, created_at, last_used_at, expires_at, content_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            entry.entry_type, entry.scope, entry.title, entry.content, entry.confidence,
            entry.source, str(entry.tags), int(entry.pinned), entry.created_at,
            entry.last_used_at, entry.expires_at, entry.content_hash,
        ),
    )
    conn.commit()
    entry.id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return entry


def retrieve(entry_id: int) -> MemoryEntry | None:
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    row = conn.execute("SELECT * FROM memory_entries WHERE id = ?", (entry_id,)).fetchone()
    conn.close()
    if row is None:
        return None
    # Rebuild entry
    return MemoryEntry(
        id=row[0],
        entry_type=row[1],
        scope=row[2],
        title=row[3],
        content=row[4],
        confidence=row[5],
        source=row[6],
        tags=str(row[7]).split(",") if row[7] else [],
        pinned=bool(row[8]),
        created_at=row[9],
        last_used_at=row[10],
        expires_at=row[11],
        content_hash=row[12],
    )


def forget(entry_id: int) -> bool:
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    conn.execute("DELETE FROM memory_entries WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()
    return True
