# Qwen-PP

A personal, local-first coding agent assistant that uses Qwen web free tier as the only reasoning brain. A local daemon provides orchestration, tools, skills, memory, sandboxing, policy enforcement, secret redaction, approvals, and run replay. A browser extension acts only as a dumb relay between Qwen web and the local daemon.

## Safety Warning
This software executes code, applies patches, commits to git, pushes to remotes, installs packages, and runs arbitrary commands through approved tool calls. All dangerous actions require approval by default. Review every approval carefully. The sandbox is the default execution environment, but local fallback exists only with explicit allowlist and approval.

## Qwen ToS Verification Warning
You must verify that using Qwen web through this assistant complies with the current Qwen Terms of Service. This tool does not make direct API calls to Qwen; all brain interaction happens through your browser session. You are responsible for ensuring your usage complies with Qwen's policies.

## Local-Only Statement
Qwen-PP runs entirely on your local machine. There are no cloud services, no telemetry, no analytics, and no external CDN dependencies. The daemon binds only to localhost with a random port.

## Quickstart
1. Build the sandbox image: `make sandbox-image`
2. Install dependencies: `make install`
3. Start the daemon: `make dev`
4. Load the browser extension from `apps/extension` in development mode.
5. Open Qwen web at https://chat.qwen.ai
6. Click Start Run in the extension sidebar.

## Architecture Summary
- Browser Extension (dumb relay): reads raw DOM text, detects simple UI states, injects text when commanded, clicks send when commanded, shows sidebar UI, copies/pastes relay content, reports session health, sends heartbeats.
- Local Daemon (smart): owns run state, prompt building, tool-call parsing, nonce validation, schema validation, policy checks, secret redaction, tool execution, memory retrieval, skill selection, sandbox supervision, crash recovery, dashboard serving.
- Sandbox: Docker-based, non-root, read-only root filesystem, workspace-only mounts, network disabled by default.
- Manual relay is first-class and uses the exact same parser and validation path as automatic DOM extraction.

## Phase Roadmap
- Phase 0: Scaffold, docs, build tooling (complete upon this commit).
- Phase 0.5: Live spike with mock Qwen page and manual relay loop.
- Phase 1: Core daemon state machine, event sourcing, SQLite WAL, auth, firewall, sandbox.
- Phase 2: Extension dumb relay, sidebar UI, DOM adapter, heartbeat, manual relay.
- Phase 3: Policy engine, approval system, local guarded fallback, secret redaction audit.
- Phase 4: Skills, memory, dashboard, debug bundle, crash recovery.
- Phase 5: E2E tests, mock Qwen page, doctor command, quality gates.

## Troubleshooting
See docs/TROUBLESHOOTING.md. For deeper debugging, run `make doctor`.
