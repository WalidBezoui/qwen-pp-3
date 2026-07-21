"""Memory inspector dashboard endpoints (function-level)."""
from daemon.qpp_daemon.memory.store import retrieve, forget, init_memory_db
from daemon.qpp_daemon.memory.search import retrieve as memory_retrieve
import sqlite3
from daemon.qpp_daemon.memory.model import MEMORY_DB_PATH


def list_entries(scope_filter: str = "global", limit: int = 50) -> list[dict]:
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    if scope_filter == "global":
        rows = conn.execute("SELECT * FROM memory_entries ORDER BY last_used_at DESC LIMIT ?", (limit,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM memory_entries WHERE scope = ? ORDER BY last_used_at DESC LIMIT ?", (scope_filter, limit)).fetchall()
    conn.close()
    return [
        {
            "id": r[0], "entry_type": r[1], "scope": r[2], "title": r[3],
            "content": r[4], "confidence": r[5], "source": r[6],
            "tags": r[7], "pinned": bool(r[8]), "created_at": r[9],
            "last_used_at": r[10], "expires_at": r[11],
        } for r in rows
    ]


def search_entries(query: str, scope_filter: str = "global") -> list[dict]:
    results = memory_retrieve(query, scope_filter=scope_filter)
    return [{"id": r.id, "title": r.title, "scope": r.scope, "entry_type": r.entry_type, "confidence": r.confidence} for r in results]


def view_entry(entry_id: int) -> dict | None:
    entry = retrieve(entry_id)
    return entry.to_dict() if entry else None


def edit_entry(entry_id: int, updates: dict) -> bool:
    init_memory_db()
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    fields = []
    values = []
    for k, v in updates.items():
        if k in ("title", "content", "tags", "confidence", "scope", "entry_type"):
            fields.append(f"{k} = ?")
            if k == "tags":
                values.append(str(v) if isinstance(v, list) else v)
            else:
                values.append(v)
    if not fields:
        conn.close()
        return False
    values.append(entry_id)
    conn.execute(f"UPDATE memory_entries SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return True


def pin_entry(entry_id: int) -> bool:
    return edit_entry(entry_id, {"pinned": True})


def forget_entry(entry_id: int) -> bool:
    return forget(entry_id)


def export_memory() -> list[dict]:
    return list_entries(scope_filter="global", limit=1000)
