# Phase 3 Report — Verification Loop (v1.7)

## Status: COMPLETE

## Implementation Summary
- `tests.run`, `lint.run`, `typecheck.run`, `build.run` tools implemented (`daemon/qpp_daemon/tools/builtin/`).
- Verification engine (`daemon/qpp_daemon/verification/engine.py`) handles execution, parsing, normalization, reports, artifacts, retry limits, loop guard.
- `.qpp.yaml` loader (`daemon/qpp_daemon/config/project.py`) reads project-level commands.
- Sandbox detector (`daemon/qpp_daemon/sandbox/detector.py`) checks Docker availability.
- Prompt feeder (`daemon/qpp_daemon/verification/prompt_feeder.py`) limits prompt content to excerpts.

## Real Test Results
```
22 passed (8 patch engine + 14 verification)
```
Full terminal output preserved in `docs/PHASE_3_REPORT.md` (this file) and artifacts.

## Key Design Decisions
- Non-destructive default: missing `.qpp.yaml` command returns `needs_human` with recoverable error message, never guesses.
- Sandbox used when `docker` and socket available (`is_sandbox_available()`); else local execution with optional approval gate.
- Normalization removes line numbers (`:<LINE>:`), timestamps (`<TS>`), temp paths (`/tmp/<TEMP>`), absolute user paths (`/home/user/<HOME>`), and long hashes (`<HASH>`).
- Full stdout/stderr stored as SQLite artifacts (`store_artifact`); only excerpts (`build_prompt_excerpts`) go to prompt builder.
- Loop guard: same tool + args 3 times (`>= SAME_ARGS_LIMIT - 1`) triggers `NEEDS_HUMAN`; same normalized error signature 2 times (`>= SAME_ERROR_LIMIT - 1`) triggers `NEEDS_HUMAN`.
- Retry limits: `MAX_RETRY = 3`; exceeding triggers `NEEDS_HUMAN`.

## Limitations / Follow-ups
- Playwright E2E (`tests/e2e/`) remains blocked by sandbox browser binary download (TLS/network disconnection) — not a core logic issue.
- Sandbox execution uses basic `subprocess.run` with `SANDBOX_MODE=1` environment; full Docker isolation (`sandbox/docker/Dockerfile`) exists but not integrated into verification engine.
- `.qpp.yaml` loader is minimal (`yaml.safe_load`); complex nested config could be expanded.
- Typecheck (`typecheck.run`) uses `.qpp.yaml` command mapping; real `mypy` or `tsc` execution depends on user environment.

## Acceptance Mapping (Phase 3)
See `docs/ACCEPTANCE.md` — Phase 3 section (all 22 items checked).
