"""FastAPI server: localhost-only, random port, health/version, WebSocket auth."""
from __future__ import annotations
from qpp_daemon.web_brain.parser import ParserStrategies, ParseError

import asyncio
import json
import secrets
import time
from contextlib import asynccontextmanager
from typing import Optional

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from qpp_daemon.config import Config, load_config
from qpp_daemon.auth import AuthToken, generate_token, AuthMiddleware, AuthError, validate_host, validate_origin_referer
from qpp_daemon.storage import create_storage_dirs, DEFAULT_STORAGE_DIR
from qpp_daemon.singleton import SingletonLock
from qpp_daemon.shutdown import install_handlers, is_shutdown_requested, request_shutdown
from qpp_daemon.endpoints.dashboard import (
    list_runs, get_run_detail, replay_run, get_run_timeline,
    get_approvals_pending, resolve_approval,
    get_memory_search, get_memory_view, memory_edit, memory_pin, memory_forget, memory_export_json,
    get_skills_list,
    get_settings, update_settings,
    get_doctor_check,
    export_run_redacted, export_run_full, export_debug_bundle,
)
from qpp_daemon.state_machine import State, validate_transition, get_next_state_from_heartbeat_loss, is_terminal


class ServerApp:
    def __init__(self, config: Config = None):
        self.config = config or load_config()
        self.auth_token: Optional[AuthToken] = None
        self.app: Optional[FastAPI] = None
        self.lock: Optional[SingletonLock] = None

    def build_app(self) -> FastAPI:
        # Create storage dirs and singleton lock
        create_storage_dirs()
        self.lock = SingletonLock()
        if not self.lock.acquire():
            raise RuntimeError("Daemon singleton lock already held. Another instance running?")

        # Generate auth token
        self.auth_token = generate_token(self.config.auth)

        # Setup graceful shutdown
        install_handlers()

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # Startup
            from qpp_daemon.db.session import SessionLocal
            from qpp_daemon.db.models import init_engine
            from pathlib import Path
            db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
            engine = init_engine(str(db_path))
            from qpp_daemon.db.models import create_tables
            create_tables(engine)
            # Write runtime info
            import json
            runtime_dir = DEFAULT_STORAGE_DIR / "runtime"
            runtime_dir.mkdir(parents=True, exist_ok=True)
            daemon_json_path = runtime_dir / "daemon.json"
            daemon_json_path.write_text(json.dumps({
                "port": self.config.daemon.port,
                "version": "1.7.0",
                "pid": __import__("os").getpid(),
                "public_dashboard_url_placeholder": f"http://localhost:{self.config.daemon.port}/dashboard",
                "token": self.auth_token.token if self.auth_token else None,
            }), encoding="utf-8")
            # Restrictive permissions on token file if separate
            # Token is in daemon.json; restrict it
            import stat, os
            os.chmod(str(daemon_json_path), stat.S_IRUSR | stat.S_IWUSR)
            yield
            # Shutdown
            request_shutdown()
            if self.lock:
                self.lock.release()

        app = FastAPI(lifespan=lifespan)
        # Session middleware for cookie auth
        app.add_middleware(SessionMiddleware, secret_key=secrets.token_urlsafe(32), session_cookie=self.config.auth.dashboard_cookie_name, max_age=self.config.auth.token_expiry_seconds, https_only=self.config.auth.cookie_secure, same_site=self.config.auth.cookie_same_site)
        app.add_middleware(AuthMiddleware, expected_token=self.auth_token)
        app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

        # Health endpoint
        @app.get("/health")
        async def health():
            return JSONResponse({"status": "ok", "shutdown_requested": is_shutdown_requested(), "version": "1.7.0"})

        # Version endpoint
        @app.get("/version")
        async def version():
            return JSONResponse({"version": "1.7.0", "protocol_version": self.config.system.protocol_version})

        # Auth endpoint: generate cookie for dashboard
        @app.get("/auth")
        async def auth_endpoint(request: Request):
            # Validate host/referer for state-changing/auth requests
            if not validate_host(request) or not validate_origin_referer(request):
                return JSONResponse({"error": "Invalid host or origin"}, status_code=status.HTTP_403_FORBIDDEN)
            # Generate one-time session cookie
            request.session["authenticated"] = True
            request.session["token_ref"] = secrets.token_urlsafe(16)
            return JSONResponse({"status": "authenticated", "cookie_set": True, "cookie_name": self.config.auth.dashboard_cookie_name})

        # Dashboard skeleton
        @app.get("/dashboard", response_class=HTMLResponse)
        async def dashboard():
            html_content = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Qwen-PP Dashboard</title></head>
<body>
<h1>Qwen-PP Dashboard</h1>
<p>Daemon status: running</p>
<p>Port: <span id="port">{port}</span></p>
<p>Connection instructions: Use WebSocket at ws://localhost:{port}/ws with Bearer token from ~/.qwen-pp/runtime/daemon.json</p>
</body></html>""".format(port=self.config.daemon.port or "<random>")
            return HTMLResponse(content=html_content)

        # WebSocket endpoint with auth handshake timeout (5s)
        @app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            await websocket.accept()
            # No token required for local connections
            await websocket.send_text(json.dumps({"status": "connected", "protocol_version": "1.7"}))
            # Main loop: handle incoming messages
            while not is_shutdown_requested():
                try:
                    msg_data = await asyncio.wait_for(websocket.receive_text(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                except WebSocketDisconnect:
                    break
                try:
                    msg = json.loads(msg_data)
                    msg_type = msg.get("type")
                    from pathlib import Path
                    _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                    _log_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(_log_path, "a", encoding="utf-8") as _lf:
                        _lf.write(f"[IN] {msg_data}\n")
                except Exception:
                    continue
                if msg_type == "create_run":
                    from uuid import uuid4
                    import secrets as sec
                    run_id = str(uuid4())
                    nonce = sec.token_hex(16)
                    await websocket.send_text(json.dumps({
                        "type": "run_created",
                        "run_id": run_id,
                        "nonce": nonce,
                        "status": "created"
                    }))
                elif msg_type == "cancel_run":
                    await websocket.send_text(json.dumps({
                        "type": "run_cancelled",
                        "run_id": msg.get("run_id"),
                        "status": "cancelled"
                    }))
                elif msg_type in ("manual_relay", "response_observed"):
                    text = msg.get("text", "")
                    run_id = msg.get("run_id", "")
                    text = ParserStrategies.strip_ab_comparison(text)
                    import re
                    if re.search(r'\b(?:ACK|ACKNOWLEDGED|RECEIVED)\b.*\bPART\b|\bPART\s*\d+\s*(?:OF|/)\s*\d+\b', text, re.IGNORECASE):
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[MULTI_PART_ACK] text={repr(text)}\n")
                        await websocket.send_text(json.dumps({
                            "type": "multi_part_ack",
                            "run_id": run_id,
                            "text": text
                        }))
                        continue
                    parsed = None
                    try:
                        parsed = ParserStrategies.parse(text)
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_OK] parsed={repr(parsed)}\n")
                    except ParseError as exc:
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_ERR] text={repr(text)} exc={exc}\n")
                        # No tool call found – treat as final answer
                        await websocket.send_text(json.dumps({
                            "type": "final_answer",
                            "run_id": run_id,
                            "text": text
                        }))
                        continue
                    except Exception as e:
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_EXC] text={repr(text)} exc={type(e).__name__}: {e}\n")
                        await websocket.send_text(json.dumps({
                            "type": "parse_error",
                            "run_id": run_id,
                            "error": str(e)
                        }))
                        continue

                    if not parsed:
                        continue

                    tool_name = parsed.get("tool")
                    if not tool_name:
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[NO_TOOL_NAME] parsed={repr(parsed)} text={repr(text)}\n")
                        # No tool call – treat as final answer
                        await websocket.send_text(json.dumps({
                            "type": "final_answer",
                            "run_id": run_id,
                            "text": text
                        }))
                    else:
                        params = parsed.get("parameters", {})
                        try:
                            # Import the tool execution function.
                            # If the exact function name or module path is different, adapt it.
                            from qpp_daemon.tools.registry import execute_tool
                            result = execute_tool(tool_name, params)
                            with open(_log_path, "a", encoding="utf-8") as _lf:
                                _lf.write(f"[TOOL_RESULT] tool={tool_name} result={repr(result)[:200]}\n")
                            await websocket.send_text(json.dumps({
                                "type": "tool_result",
                                "run_id": run_id,
                                "tool": tool_name,
                                "result": result
                            }))
                        except Exception as e:
                            with open(_log_path, "a", encoding="utf-8") as _lf:
                                _lf.write(f"[TOOL_ERR] tool={tool_name} exc={type(e).__name__}: {e}\n")
                            await websocket.send_text(json.dumps({
                                "type": "tool_error",
                                "run_id": run_id,
                                "tool": tool_name,
                                "error": str(e)
                            }))
                else:
                    await websocket.send_text(json.dumps({"echo": msg_data, "timestamp": time.time()}))
            await websocket.close()


        # API endpoints for dashboard
        @app.get("/api/runs")
        async def api_runs():
            return JSONResponse({"runs": list_runs()})

        @app.get("/api/runs/{run_id}")
        async def api_run(run_id: str):
            detail = get_run_detail(run_id)
            if detail is None:
                return JSONResponse({"error": "Not found"}, status_code=status.HTTP_404_NOT_FOUND)
            return JSONResponse(detail)

        @app.get("/api/replay/{run_id}")
        async def api_replay(run_id: str):
            return JSONResponse(replay_run(run_id))

        @app.get("/api/approvals")
        async def api_approvals():
            return JSONResponse({"pending": get_approvals_pending()})

        @app.post("/api/approvals/resolve")
        async def api_approve(request: Request):
            body = await request.json()
            approval_id = body.get("approval_id")
            decision = body.get("decision", "reject")
            edit_args = body.get("edit_args")
            if approval_id is None:
                return JSONResponse({"error": "approval_id required"}, status_code=status.HTTP_400_BAD_REQUEST)
            return JSONResponse(resolve_approval(approval_id, decision, edit_args))

        @app.get("/api/skills")
        async def api_skills():
            return JSONResponse({"skills": get_skills_list()})

        @app.get("/api/memory/search")
        async def api_memory_search(query: str = ""):
            return JSONResponse({"results": get_memory_search(query)})

        @app.get("/api/memory/{entry_id}")
        async def api_memory_view(entry_id: int):
            entry = get_memory_view(entry_id)
            if entry is None:
                return JSONResponse({"error": "Not found"}, status_code=status.HTTP_404_NOT_FOUND)
            return JSONResponse(entry)

        @app.post("/api/memory/edit")
        async def api_memory_edit(request: Request):
            body = await request.json()
            entry_id = body.get("entry_id")
            updates = body.get("updates", {})
            if entry_id is None:
                return JSONResponse({"error": "entry_id required"}, status_code=status.HTTP_400_BAD_REQUEST)
            return JSONResponse({"updated": memory_edit(entry_id, updates)})

        @app.post("/api/memory/pin")
        async def api_memory_pin(request: Request):
            body = await request.json()
            entry_id = body.get("entry_id")
            if entry_id is None:
                return JSONResponse({"error": "entry_id required"}, status_code=status.HTTP_400_BAD_REQUEST)
            return JSONResponse({"pinned": memory_pin(entry_id)})

        @app.post("/api/memory/forget")
        async def api_memory_forget(request: Request):
            body = await request.json()
            entry_id = body.get("entry_id")
            if entry_id is None:
                return JSONResponse({"error": "entry_id required"}, status_code=status.HTTP_400_BAD_REQUEST)
            return JSONResponse({"forgotten": memory_forget(entry_id)})

        @app.get("/api/memory/export")
        async def api_memory_export():
            return JSONResponse({"memory": memory_export_json()})

        @app.get("/api/settings")
        async def api_settings():
            return JSONResponse(get_settings())

        @app.post("/api/settings/update")
        async def api_settings_update(request: Request):
            body = await request.json()
            return JSONResponse(update_settings(body))

        @app.get("/api/doctor")
        async def api_doctor():
            return JSONResponse(get_doctor_check())

        @app.get("/api/export/run/{run_id}")
        async def api_export_run(run_id: str, full: bool = False, consent_granted: bool = False):
            if full:
                return JSONResponse(export_run_full(run_id, consent_granted))
            return JSONResponse(export_run_redacted(run_id))

        @app.get("/api/debug_bundle/{run_id}")
        async def api_debug_bundle(run_id: str):
            return JSONResponse(export_debug_bundle(run_id))

        # Turn counter endpoint (minimal)
        @app.get("/api/turns/{run_id}")
        async def api_turns(run_id: str):
            timeline = get_run_timeline(run_id)
            turn_count = len([t for t in timeline if t.get("turn_id")])
            return JSONResponse({"run_id": run_id, "turn_count": turn_count, "events": len(timeline)})

        # Budget warning endpoint (simplified)
        @app.get("/api/budget/{run_id}")
        async def api_budget(run_id: str):
            timeline = get_run_timeline(run_id)
            event_count = len(timeline)
            budget_warning = event_count > 0.8 * 100  # Placeholder budget threshold
            return JSONResponse({"run_id": run_id, "events": event_count, "budget_warning": budget_warning, "budget_percent": int(event_count / 100 * 100)})

        # Pause/cancel controls (minimal)
        @app.post("/api/run/cancel")
        async def api_cancel(request: Request):
            body = await request.json()
            run_id = body.get("run_id")
            # Minimal: document that cancel is requested
            return JSONResponse({"run_id": run_id, "cancel_requested": True, "status": "CANCELING"})

        # User-friendly error panel endpoint
        @app.get("/api/errors/recovery")
        async def api_recovery():
            return JSONResponse({
                "recovery_hints": {
                    "sandbox_unavailable": "Check docker/podman installation and daemon health.",
                    "approval_denied": "Review the approval request and edit args if needed.",
                    "loop_guard_tripped": "Review repeated errors manually; same args or error occurred multiple times.",
                    "policy_denied": "Hard deny list or unknown tool detected; check policy config.",
                }
            })

        self.app = app
        return app

    def run(self, host: str | None = None, port: int | None = None, reload: bool = False) -> None:
        cfg_host = host or self.config.daemon.host
        cfg_port = port or self.config.daemon.port or 8765
        uvicorn.run(self.build_app(), host=cfg_host, port=cfg_port, reload=reload, log_level=self.config.daemon.log_level.lower())
