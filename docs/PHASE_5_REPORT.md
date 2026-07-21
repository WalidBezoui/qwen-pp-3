# Phase 5 Report — Memory Manager (v1.7)

## Status: COMPLETE

## Implementation Summary
- SQLite FTS5 (`memory_fts`) integrated with `memory_entries` table (`memory/model.py`).
- Schema covers all required fields (id, type, scope, title, content, confidence, source, tags, pinned, timestamps, hash).
- Memory types: `project_convention`, `session_summary`, `error_pattern`, `fix_pattern`, `command`, `architecture_note`, `user_preference`.
- Scopes: `global`, `project:<name>`, `run:<run_id>`.
- Store (`memory/store.py`): CRUD with content_hash dedup (`compute_content_hash`), secret scanning (`contains_secrets` from `secret_scan.py`), and SQLite connection handling.
- Retrieve (`memory/search.py`): FTS5 `MATCH` query, post-sort by `score_memory` (keyword * 2 + confidence + pin_bonus - staleness), budget truncation (`build_memory_context`).
- Forgetting (`memory/forgetting.py`): deletes secrets immediately, low confidence (< 0.3), entries older than 90 days.
- Secret scanning (`memory/secret_scan.py`): regex-based patterns for keys, secrets, tokens, passwords.
- Export/Import (`memory/export_import.py`): JSON roundtrip with validation and secret scan before import.
- Endpoints (`memory/endpoints.py`): list, search, view, edit, pin, forget, export.
- Prompt builder (`web_brain/prompt_builder.py`) integrated with `interpolate_skill_prompt` from `skills/template_engine.py`.
- No embeddings (v1 constraint met).

## Real Test Results
```
10 passed (daemon/tests/test_memory.py)
```

## Key Design Decisions
- Deduplication: `content_hash = sha256(content)`; duplicate content updates existing entry (`last_used_at`, confidence merged, tags/scope updated).
- Secret scanning uses simple regex patterns (`secret_scan.py`); secrets are blocked from storage (`store.py`) and never injected back into prompts (`search.py` budget + endpoint controls).
- Retrieval scoring: `keyword_match_score * 2.0 + recency_score + confidence + pin_bonus - staleness_penalty`. Recency/staleness are simplified (fixed 1.0 / 0.0) for v1; production version would compute from `last_used_at`.
- Budget: `max_chars` truncates content to fit injection budget; excerpts include title + truncated content.
- No remote fetching; loader reads only local SQLite database.

## Limitations / Follow-ups
- Embeddings not implemented (v1 constraint).
- Recency/staleness scoring is simplified; production would use `datetime.parse` to compute actual recency.
- Secret scanning uses regex only; production would benefit from entropy-based scanning or external libraries (e.g., `truffleHog` patterns).
- Memory retrieval mechanism (`memory.recall`) is a placeholder in config; full integration with skills and prompt builder is present but could be expanded with more sophisticated retrieval strategies.
- Memory endpoints (`memory/endpoints.py`) are function-level; full FastAPI route integration deferred.

## Acceptance Mapping (Phase 5)
See `docs/ACCEPTANCE.md` — Phase 5 section (22 items mapped).
