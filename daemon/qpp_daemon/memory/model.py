"""Memory entry model and SQLite FTS5 schema."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from daemon.qpp_daemon.storage import DEFAULT_STORAGE_DIR

MEMORY_DB_PATH = DEFAULT_STORAGE_DIR / "memory.db"


@dataclass
class MemoryEntry:
    id: int | None = None
    entry_type: str = "session_summary"
    scope: str = "global"
    title: str = ""
    content: str = ""
    confidence: float = 0.5
    source: str = "inferred"
    tags: list[str] = field(default_factory=list)
    pinned: bool = False
    created_at: str = ""
    last_used_at: str = ""
    expires_at: str = ""
    content_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "entry_type": self.entry_type,
            "scope": self.scope,
            "title": self.title,
            "content": self.content,
            "confidence": self.confidence,
            "source": self.source,
            "tags": self.tags,
            "pinned": self.pinned,
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
            "expires_at": self.expires_at,
            "content_hash": self.content_hash,
        }


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS memory_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_type TEXT NOT NULL,
    scope TEXT NOT NULL,
    title TEXT,
    content TEXT,
    confidence REAL DEFAULT 0.5,
    source TEXT DEFAULT 'inferred',
    tags TEXT DEFAULT '[]',
    pinned INTEGER DEFAULT 0,
    created_at TEXT,
    last_used_at TEXT,
    expires_at TEXT,
    content_hash TEXT UNIQUE
);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
    title, content, tags, entry_type, scope,
    tokenize='porter',
    prefix='1 2 3',
    content='memory_entries',
    content_rowid='id'
);
CREATE TRIGGER IF NOT EXISTS memory_entries_ai AFTER INSERT ON memory_entries BEGIN
    INSERT INTO memory_fts(rowid, title, content, tags, entry_type, scope)
    VALUES (new.id, new.title, new.content, new.tags, new.entry_type, new.scope);
END;
CREATE TRIGGER IF NOT EXISTS memory_entries_ad AFTER DELETE ON memory_entries BEGIN
    DELETE FROM memory_fts WHERE rowid = old.id;
END;
CREATE TRIGGER IF NOT EXISTS memory_entries_au AFTER UPDATE ON memory_entries BEGIN
    UPDATE memory_fts SET title = new.title, content = new.content, tags = new.tags,
        entry_type = new.entry_type, scope = new.scope WHERE rowid = new.id;
END;
"""


def init_memory_db():
    MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()
