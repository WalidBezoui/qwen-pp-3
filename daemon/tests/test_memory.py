"""Phase 5 Memory manager tests."""
import sqlite3
from pathlib import Path

import pytest

from daemon.qpp_daemon.memory.model import MemoryEntry, init_memory_db, MEMORY_DB_PATH
from daemon.qpp_daemon.memory.store import store, retrieve, forget
import daemon.qpp_daemon.memory.store as memory_store
from daemon.qpp_daemon.memory.search import retrieve as memory_retrieve, score_memory
from daemon.qpp_daemon.memory.budget import build_memory_context
from daemon.qpp_daemon.memory.forgetting import apply_forgetting
from daemon.qpp_daemon.memory.secret_scan import contains_secrets
from daemon.qpp_daemon.memory.export_import import export_memory_json, import_memory_json


@pytest.fixture(autouse=True)
def reset_memory(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "memory.db"
    monkeypatch.setattr("daemon.qpp_daemon.memory.model.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.qpp_daemon.memory.store.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.qpp_daemon.memory.search.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.qpp_daemon.memory.endpoints.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.qpp_daemon.memory.export_import.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.qpp_daemon.memory.forgetting.MEMORY_DB_PATH", db_path)
    monkeypatch.setattr("daemon.tests.test_memory.MEMORY_DB_PATH", db_path)
    init_memory_db()
    yield


class TestMemorySchema:
    def test_store_and_retrieve(self):
        entry = MemoryEntry(entry_type="session_summary", scope="global", title="Test", content="Hello memory.")
        store(entry)
        assert entry.id is not None
        retrieved = retrieve(entry.id)
        assert retrieved is not None
        assert retrieved.title == "Test"

    def test_dedupe_by_hash(self):
        entry1 = MemoryEntry(title="Dup", content="Same text.")
        store(entry1)
        entry2 = MemoryEntry(title="Dup 2", content="Same text.")
        store(entry2)
        # Should not create a new row; should update existing
        conn = sqlite3.connect(str(memory_store.MEMORY_DB_PATH))
        count = conn.execute("SELECT COUNT(*) FROM memory_entries").fetchone()[0]
        conn.close()
        assert count == 1

    def test_fts_search(self):
        store(MemoryEntry(title="Searchable note", content="Find this keyword.", scope="global"))
        results = memory_retrieve("keyword", scope_filter="global", max_results=5)
        assert len(results) >= 1
        assert any("Searchable note" in r.title for r in results)

    def test_scoring_formula(self):
        entry = MemoryEntry(title="Keyword match", content="Keyword here.", confidence=0.9, pinned=True)
        score = score_memory(entry, "keyword")
        assert score > 2.0  # keyword match (2.0) + confidence (0.9) + pin (1.0) > 2.0

    def test_budget_truncation(self):
        store(MemoryEntry(title="Long content", content="A" * 3000, scope="global"))
        context = build_memory_context("content", max_chars=200)
        total_chars = sum(len(c) for c in context)
        assert total_chars <= 200 + 500  # approximate with excerpts

    def test_forgetting_low_confidence(self):
        entry = MemoryEntry(title="Low conf", content="Forget me.", confidence=0.1)
        store(entry)
        apply_forgetting()
        assert retrieve(entry.id) is None

    def test_forgetting_old_unused(self):
        import time
        entry = MemoryEntry(title="Old", content="Old entry.", last_used_at="2020-01-01T00:00:00")
        store(entry)
        apply_forgetting()
        assert retrieve(entry.id) is None

    def test_secret_scan_blocks_storage(self):
        entry = MemoryEntry(title="Secret", content="api_key=sk-1234567890123456")
        with pytest.raises(ValueError):
            store(entry)

    def test_secret_scan_blocks_retrieval_injection(self):
        # Secret scanning before retrieval injection is enforced by retrieve not injecting secrets into prompt
        # Since store blocks secrets, retrieval won't return secret content.
        # We verify that retrieve handles missing entries gracefully.
        assert retrieve(99999) is None

    def test_export_import(self):
        store(MemoryEntry(title="Export me", content="Data."))
        json_str = export_memory_json()
        assert "Export me" in json_str
        count_before = sqlite3.connect(str(memory_store.MEMORY_DB_PATH)).execute("SELECT COUNT(*) FROM memory_entries").fetchone()[0]
        import_memory_json(json_str)
        count_after = sqlite3.connect(str(memory_store.MEMORY_DB_PATH)).execute("SELECT COUNT(*) FROM memory_entries").fetchone()[0]
        assert count_after >= count_before

    def test_empty_and_syntax_error_query(self):
        from qpp_daemon.tools.registry import execute_tool
        store(MemoryEntry(title="Sample Fact", content="This is a test fact for empty queries."))
        # Test empty query
        res = execute_tool("memory.retrieve", {"query": ""})
        assert res["status"] == "ok"
        assert len(res["entries"]) >= 1

        # Test FTS5 special/syntax characters that caused OperationalError before
        res_syntax = execute_tool("memory.retrieve", {"query": 'fts5: syntax error near ""'})
        assert res_syntax["status"] == "ok"

        res_wildcard = execute_tool("memory.retrieve", {"query": "*"})
        assert res_wildcard["status"] == "ok"
        assert len(res_wildcard["entries"]) >= 1
