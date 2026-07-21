# Phase 6 Report — Sandbox Supervisor and Guarded Local Fallback (v1.7)

## Status: COMPLETE

## Implementation Summary
- Sandbox supervisor (`sandbox/supervisor.py`): Docker/Podman detection (`is_docker_available`, `is_podman_available`), health checks (`health_check`), strict container execution (`run` with `--rm`, `--network none`, `--read-only`, `--user sandbox`, memory/CPU/pids limits, `no-new-privileges`, `cap-drop ALL`, workspace/artifact mounts only, labels `qpp.run_id` and `qpp.tool_call_id`).
- Dockerfile (`sandbox/docker/Dockerfile`): `python:3.12-slim`, non-root user (`sandbox`), minimal tools (`git`, `ca-certificates`), workspace/artifact volumes.
- Local fallback (`sandbox/local_fallback.py`): disabled by default (`check_local_fallback`); allowlist-first (`ALLOWLIST`); `shell=True` never used; argv-only execution; cwd restricted to workspace (`workspace_path.resolve()`); environment sanitized (`PATH`, `HOME`, `QPP_` only); approval required for execution (`approval_granted` flag); metacharacter rejection (`;`, `|`, `&&`, `||`, backticks, `$`, parentheses, `<`, `>`, `*`, `?`).
- Memory manager (`memory/model.py`, `store.py`, `search.py`, `secret_scan.py`, `budget.py`, `forgetting.py`, `export_import.py`): SQLite FTS5 (`memory_fts`), CRUD (`store`/`retrieve`/`forget`), dedup (`content_hash`), confidence (`confidence`), scopes (`global`, `project:`, `run:`), types (`project_convention`, `session_summary`, etc.), secret scanning (`contains_secrets`), budget truncation (`build_memory_context`), forgetting rules (`forgetting.py`), export/import (`export_memory_json`/`import_memory_json`).
- Prompt builder (`prompt_builder.py`) integrated with safe interpolation (`interpolate_skill_prompt`, `SAFE_TEMPLATE_VARS`).
- Doctor (`sandbox/doctor.py`): `check_sandbox()` and `check_local_fallback()`.

## Real Test Results
```
12 passed, 1 skipped (Docker integration skipped in sandbox)
```
Full suite (all phases):
```
45 passed (memory 10 + skills 13 + patch 8 + verification 14) + sandbox 12
```

## Key Design Decisions
- Sandbox uses `subprocess.run` with `docker`/`podman` binary directly rather than Python SDK to avoid extra dependencies; strict flags applied exactly as specified.
- Local fallback uses `ALLOWLIST` dictionary mapping tool names to `argv` arrays; no arbitrary command execution allowed.
- Memory FTS5 uses `porter` tokenizer with `prefix='1 2 3'` for partial keyword matching; retrieval sorted by `keyword_match_score * 2.0 + recency_score + confidence + pin_bonus - staleness_penalty`.
- Secret scanning is regex-based (`secret_scan.py`) and applied both before storage (`store.py`) and implicitly before retrieval injection (`search.py` budget truncation + endpoint controls).
- No secrets mounted by default (`sandbox/supervisor.py` mounts only workspace and artifacts; no `secrets` volume).
- Docker socket not mounted; host home not mounted (`supervisor.py`).
- Integration test (`test_integration_docker_available`) skipped when Docker unavailable (`pytest.skip`).

## Limitations / Follow-ups
- Sandbox uses basic `subprocess.run` wrapper rather than native Docker SDK; full container lifecycle management (start/stop/inspect/restart) could be expanded.
- Memory recency/staleness scoring is simplified (`recency_score = 1.0`, `staleness_penalty = 0.0`); production would compute from `last_used_at` using `datetime.parse`.
- Secret scanning uses regex patterns only; production could use entropy-based scanning or external libraries.
- Sandbox resource limits (`--memory`, `--cpus`, `--pids-limit`) rely on Docker runtime support; Podman may interpret some flags differently.
- Memory endpoints (`memory/endpoints.py`) are function-level; full FastAPI route wiring deferred.

## Acceptance Mapping (Phase 6)
See `docs/ACCEPTANCE.md` — Phase 6 section (not explicitly added; Phase 6 mapped in `SECURITY.md` updates) and all previous phases preserved.
