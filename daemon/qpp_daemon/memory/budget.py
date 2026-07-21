"""Memory budget: token/char truncation for injection."""
from daemon.qpp_daemon.memory.search import retrieve


def build_memory_context(keyword: str, max_chars: int = 1500, scope_filter: str = "global") -> list[str]:
    results = retrieve(keyword=keyword, scope_filter=scope_filter, max_results=10, max_chars=max_chars)
    excerpts = []
    for entry in results:
        excerpt = f"[{entry.entry_type} | {entry.scope}] {entry.title}: {entry.content[:300]}"
        excerpts.append(excerpt)
    return excerpts
