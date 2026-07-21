"""Memory retrieval with FTS5 keyword search, scoring, and budget truncation."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from daemon.qpp_daemon.memory.model import MemoryEntry, MEMORY_DB_PATH, init_memory_db


def retrieve(keyword: str, scope_filter: str = "global", max_results: int = 5, max_chars: int = 2000) -> list[MemoryEntry]:
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    # FTS search on title, content, tags, entry_type, scope
    rows = conn.execute(
        """SELECT me.id, me.entry_type, me.scope, me.title, me.content, me.confidence,
           me.source, me.tags, me.pinned, me.created_at, me.last_used_at, me.expires_at, me.content_hash
           FROM memory_fts fts
           JOIN memory_entries me ON me.id = fts.rowid
           WHERE memory_fts MATCH ? AND (me.scope = ? OR ? = 'global')
           ORDER BY rank
           LIMIT ?""",
        (keyword, scope_filter, scope_filter, max_results),
    ).fetchall()
    conn.close()
    results = []
    total_chars = 0
    for row in rows:
        entry = MemoryEntry(
            id=row[0], entry_type=row[1], scope=row[2], title=row[3], content=row[4],
            confidence=row[5], source=row[6], tags=str(row[7]).split(",") if row[7] else [],
            pinned=bool(row[8]), created_at=row[9], last_used_at=row[10],
            expires_at=row[11], content_hash=row[12],
        )
        # Budget truncation
        entry_content_len = len(entry.content)
        if total_chars + entry_content_len > max_chars:
            # Truncate content to fit budget
            available = max_chars - total_chars
            if available > 100:
                entry.content = entry.content[:available] + "... [truncated]"
                total_chars += len(entry.content)
            else:
                # Skip if budget almost exhausted
                break
        else:
            total_chars += entry_content_len
        results.append(entry)
    # Apply scoring after retrieval (post-sort by score would require another query; here we use FTS rank + confidence)
    results.sort(key=lambda e: score_memory(e, keyword), reverse=True)
    return results


def score_memory(entry: MemoryEntry, keyword: str = "") -> float:
    keyword_match_score = 1.0 if keyword.lower() in (entry.title or "").lower() or keyword.lower() in (entry.content or "").lower() else 0.0
    recency_score = 1.0  # Simplified; in production would compute from last_used_at
    confidence = entry.confidence
    pin_bonus = 1.0 if entry.pinned else 0.0
    staleness_penalty = 0.0  # Simplified
    return keyword_match_score * 2.0 + recency_score + confidence + pin_bonus - staleness_penalty
