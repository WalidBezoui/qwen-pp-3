"""FastAPI server: localhost-only, random port, health/version, WebSocket auth. v1.8 multi-brain."""
from __future__ import annotations
from qpp_daemon.web_brain.parser import ParserStrategies, ParseError, PROTOCOL_VERSION

import asyncio
import json
import secrets
import time
from contextlib import asynccontextmanager
from typing import Optional, Dict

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
from qpp_daemon.web_brain.providers import get_provider, is_supported, list_providers, detect_from_origin


class ServerApp:
    def __init__(self, config: Config = None):
        self.config = config or load_config()
        self.auth_token: Optional[AuthToken] = None
        self.app: Optional[FastAPI] = None
        self.lock: Optional[SingletonLock] = None
        self.bound_runs: Dict[str, Dict] = {}

    def build_app(self) -> FastAPI:
        create_storage_dirs()
        self.lock = SingletonLock()
        if not self.lock.acquire():
            raise RuntimeError("Daemon singleton lock already held. Another instance running?")

        self.auth_token = generate_token(self.config.auth)
        install_handlers()

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            from qpp_daemon.db.models import init_engine
            from pathlib import Path
            db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
            engine = init_engine(str(db_path))
            from qpp_daemon.db.models import create_tables
            create_tables(engine)
            runtime_dir = DEFAULT_STORAGE_DIR / "runtime"
            runtime_dir.mkdir(parents=True, exist_ok=True)
            daemon_json_path = runtime_dir / "daemon.json"
            daemon_json_path.write_text(json.dumps({
                "port": self.config.daemon.port,
                "version": "1.8.0",
                "protocol_version": PROTOCOL_VERSION,
                "pid": __import__("os").getpid(),
                "public_dashboard_url_placeholder": f"http://localhost:{self.config.daemon.port}/dashboard",
                "token": self.auth_token.token if self.auth_token else None,
                "supported_providers": [p.id for p in list_providers()],
            }), encoding="utf-8")
            import stat, os
            os.chmod(str(daemon_json_path), stat.S_IRUSR | stat.S_IWUSR)
            yield
            request_shutdown()
            if self.lock:
                self.lock.release()

        app = FastAPI(lifespan=lifespan)
        app.add_middleware(SessionMiddleware, secret_key=secrets.token_urlsafe(32), session_cookie=self.config.auth.dashboard_cookie_name, max_age=self.config.auth.token_expiry_seconds, https_only=self.config.auth.cookie_secure, same_site=self.config.auth.cookie_same_site)
        app.add_middleware(AuthMiddleware, expected_token=self.auth_token)
        app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

        @app.get("/health")
        async def health():
            return JSONResponse({"status": "ok", "shutdown_requested": is_shutdown_requested(), "version": "1.8.0", "protocol_version": PROTOCOL_VERSION})

        @app.get("/version")
        async def version():
            return JSONResponse({"version": "1.8.0", "protocol_version": self.config.system.protocol_version, "supported_providers": [p.id for p in list_providers()]})

        @app.get("/auth")
        async def auth_endpoint(request: Request):
            if not validate_host(request) or not validate_origin_referer(request):
                return JSONResponse({"error": "Invalid host or origin"}, status_code=status.HTTP_403_FORBIDDEN)
            request.session["authenticated"] = True
            request.session["token_ref"] = secrets.token_urlsafe(16)
            return JSONResponse({"status": "authenticated", "cookie_set": True, "cookie_name": self.config.auth.dashboard_cookie_name})

        @app.get("/dashboard", response_class=HTMLResponse)
        async def dashboard():
            providers_str = ", ".join([p.display_name for p in list_providers()])
            html_content = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>QPP Dashboard v1.8</title></head>
<body>
<h1>QPP Dashboard v1.8 (Qwen-PP + DeepSeek)</h1>
<p>Daemon status: running</p>
<p>Port: <span id="port">{self.config.daemon.port or "<random>"}</span></p>
<p>Providers: {providers_str}</p>
<p>Protocol: {PROTOCOL_VERSION}</p>
<p>Connection: ws://localhost:{self.config.daemon.port or 8765}/ws</p>
</body></html>"""
            return HTMLResponse(content=html_content)

        @app.get("/api/providers")
        async def api_providers():
            provs = []
            for p in list_providers():
                provs.append({
                    "id": p.id,
                    "display_name": p.display_name,
                    "origins": p.origins,
                    "match_patterns": p.match_patterns,
                    "tos_url": p.tos_url,
                    "auto_send_defaults": p.auto_send_defaults,
                })
            return JSONResponse({"providers": provs, "default": self.config.brain.default, "supported": self.config.brain.supported})

        @app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            await websocket.accept()
            await websocket.send_text(json.dumps({"status": "connected", "protocol_version": PROTOCOL_VERSION, "supported_providers": [p.id for p in list_providers()]}))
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
                    raw_provider = msg.get("provider") or msg.get("origin") or ""
                    provider_obj = None
                    if raw_provider and "http" in raw_provider:
                        provider_obj = detect_from_origin(raw_provider)
                    else:
                        pid = (raw_provider or self.config.brain.default or "qwen").lower()
                        provider_obj = get_provider(pid)
                    provider_id = provider_obj.id
                    if not is_supported(provider_id):
                        provider_id = "qwen"
                        provider_obj = get_provider("qwen")

                    run_id = str(uuid4())
                    nonce = sec.token_hex(16)
                    task = msg.get("task") or msg.get("prompt") or "No task"

                    from qpp_daemon.orchestration import generate_initial_plan, generate_ai_plan, PlanExecutor
                    from qpp_daemon.orchestration.machine import SmartPipelineMachine, AI_RESPONSE_SPEC
                    # Dynamic AI-driven plan generation
                    ai_raw_text = msg.get("ai_plan_response", "")
                    plan = generate_ai_plan(task, provider_id=provider_id, ai_raw_text=ai_raw_text)
                    # Initialize smart pipeline machine for this run
                    pipeline_machine = SmartPipelineMachine()
                    pipeline_machine.state.run_id = run_id
                    pipeline_machine.state.plan = plan
                    pipeline_machine.state.current_state = "AWAITING_PLAN_APPROVAL"
                    pipeline_machine.state.current_display_result = "Plan generated. Waiting for user Proceed."
                    executor = PlanExecutor(plan)
                    # Store pipeline machine and executor in bound run for future step execution
                    self.bound_runs[run_id] = {
                        "provider": provider_id,
                        "bound_tab_id": None,
                        "created_at": time.time(),
                        "nonce": nonce,
                        "executor": executor,
                        "pipeline_machine": pipeline_machine,
                        "plan": plan,
                        "task": task,
                        "skill_prompt": msg.get("skill_prompt", ""),
                        "memory_items": msg.get("memory_items", []),
                        "available_tools": msg.get("available_tools", None),
                    }

                    try:
                        from qpp_daemon.db.models import Run, init_engine
                        from sqlalchemy.orm import Session
                        from pathlib import Path
                        db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
                        engine = init_engine(str(db_path))
                        with Session(engine) as session:
                            run_obj = Run(
                                run_id=run_id,
                                session_nonce=nonce,
                                state="AWAITING_PLAN_APPROVAL",
                                protocol_version=PROTOCOL_VERSION,
                                provider=provider_id,
                            )
                            session.add(run_obj)
                            session.commit()
                    except Exception:
                        pass

                    await websocket.send_text(json.dumps({
                        "type": "run_created",
                        "run_id": run_id,
                        "nonce": nonce,
                        "provider": provider_id,
                        "status": "awaiting_plan_approval",
                        "protocol_version": PROTOCOL_VERSION,
                        "plan": plan.to_dict(),
                    }))
                    await asyncio.sleep(0.1)
                    await websocket.send_text(json.dumps({
                        "type": "plan_update",
                        "run_id": run_id,
                        "provider": provider_id,
                        "plan": plan.to_dict(),
                    }))

                elif msg_type == "proceed_plan":
                    run_id = msg.get("run_id") or msg.get("runId")
                    bound = self.bound_runs.get(run_id)
                    if bound and bound.get("executor"):
                        executor = bound["executor"]
                        executor.approve_and_start()
                        # Update smart pipeline machine
                        pipeline_machine = bound.get("pipeline_machine")
                        if pipeline_machine:
                            pipeline_machine.proceed(external_executor=executor)
                            # Sync state
                            bound["pipeline_state"] = pipeline_machine.get_current_display()
                        provider_id = bound["provider"]
                        task = bound.get("task", "No task")
                        
                        await websocket.send_text(json.dumps({
                            "type": "plan_update",
                            "run_id": run_id,
                            "provider": provider_id,
                            "plan": executor.plan.to_dict(),
                            "pipeline_state": pipeline_machine.get_current_display() if pipeline_machine else None,
                            "message": "Implementation started. Executing step 1.",
                        }))
                        
                        try:
                            from qpp_daemon.web_brain.prompt_builder import build_prompt
                            prompt_packet = build_prompt(
                                run_id=run_id,
                                task=task,
                                skill_prompt=bound.get("skill_prompt", ""),
                                memory_items=bound.get("memory_items", []),
                                available_tools=bound.get("available_tools", None),
                                provider_id=provider_id,
                                plan_context=executor.build_step_context(),
                            )
                            bound["nonce"] = prompt_packet.get("nonce", "")
                            await asyncio.sleep(0.1)
                            await websocket.send_text(json.dumps({
                                "type": "inject_prompt",
                                "run_id": run_id,
                                "provider": provider_id,
                                "prompt": prompt_packet.get("prompt", ""),
                                "nonce": prompt_packet.get("nonce", ""),
                            }))
                        except Exception:
                            pass

                elif msg_type == "tab_registered":
                    run_id = msg.get("run_id")
                    origin = msg.get("origin") or msg.get("url") or ""
                    tab_id = msg.get("tab_id")
                    provider_guess = detect_from_origin(origin).id if origin else get_provider(msg.get("provider", "qwen")).id
                    if run_id and run_id in self.bound_runs:
                        existing = self.bound_runs[run_id]
                        if existing.get("provider") and existing["provider"] != provider_guess:
                            await websocket.send_text(json.dumps({
                                "type": "provider_mismatch",
                                "run_id": run_id,
                                "expected_provider": existing["provider"],
                                "attempted_provider": provider_guess,
                                "message": f"Provider mismatch: run bound to {existing['provider']} but tab claims {provider_guess}. Explicit rebind required.",
                            }))
                            continue
                        existing["bound_tab_id"] = tab_id
                        try:
                            from qpp_daemon.db.models import init_engine
                            from sqlalchemy.orm import Session
                            from sqlalchemy import update
                            from qpp_daemon.db.models import Run
                            from pathlib import Path
                            db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
                            engine = init_engine(str(db_path))
                            with Session(engine) as session:
                                session.execute(update(Run).where(Run.run_id == run_id).values(bound_tab_id=str(tab_id), bound_provider=provider_guess))
                                session.commit()
                        except Exception:
                            pass
                    else:
                        if run_id:
                            self.bound_runs[run_id] = {
                                "provider": provider_guess,
                                "bound_tab_id": tab_id,
                                "created_at": time.time(),
                            }
                    await websocket.send_text(json.dumps({"type": "tab_registered_ack", "run_id": run_id, "provider": provider_guess}))

                elif msg_type == "rebind_run":
                    run_id = msg.get("run_id")
                    new_provider = get_provider(msg.get("provider", "qwen")).id
                    tab_id = msg.get("tab_id")
                    consent = msg.get("consent", False)
                    if not consent:
                        await websocket.send_text(json.dumps({"type": "rebind_denied", "run_id": run_id, "reason": "Explicit consent required for provider rebind"}))
                        continue
                    if run_id in self.bound_runs:
                        self.bound_runs[run_id]["provider"] = new_provider
                        self.bound_runs[run_id]["bound_tab_id"] = tab_id
                    await websocket.send_text(json.dumps({"type": "rebind_ok", "run_id": run_id, "provider": new_provider}))

                elif msg_type == "cancel_run":
                    run_id = msg.get("run_id")
                    if run_id in self.bound_runs:
                        del self.bound_runs[run_id]
                    await websocket.send_text(json.dumps({
                        "type": "run_cancelled",
                        "run_id": run_id,
                        "status": "cancelled"
                    }))

                elif msg_type in ("manual_relay", "response_observed"):
                    text = msg.get("text", "")
                    run_id = msg.get("run_id", "")
                    provider_hint = msg.get("provider") or msg.get("origin") or ""
                    if "http" in provider_hint:
                        provider_obj = detect_from_origin(provider_hint)
                    else:
                        provider_obj = get_provider(provider_hint or "qwen")
                    provider_id = provider_obj.id
                    if run_id in self.bound_runs:
                        known_provider = self.bound_runs[run_id].get("provider")
                        if known_provider:
                            provider_id = known_provider
                            provider_obj = get_provider(provider_id)

                    try:
                        text_cleaned_for_check = provider_obj.clean_response_text(text)
                    except Exception:
                        text_cleaned_for_check = text

                    text = ParserStrategies.strip_ab_comparison(text)
                    text = ParserStrategies.clean_thinking_tags(text)

                    import re
                    if re.search(r'\b(?:ACK|ACKNOWLEDGED|RECEIVED)\b.*\bPART\b|\bPART\s*\d+\s*(?:OF|/)\s*\d+\b', text, re.IGNORECASE):
                        from pathlib import Path
                        _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[MULTI_PART_ACK] provider={provider_id} text={repr(text)}\n")
                        await websocket.send_text(json.dumps({
                            "type": "multi_part_ack",
                            "run_id": run_id,
                            "provider": provider_id,
                            "text": text
                        }))
                        continue

                    parsed = None
                    try:
                        parsed = ParserStrategies.parse(text, provider_id=provider_id)
                        from pathlib import Path
                        _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_OK] provider={provider_id} parsed={repr(parsed)}\n")
                    except ParseError as exc:
                        from pathlib import Path
                        _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_ERR] provider={provider_id} text={repr(text)} exc={exc}\n")
                        await websocket.send_text(json.dumps({
                            "type": "final_answer",
                            "run_id": run_id,
                            "provider": provider_id,
                            "text": text_cleaned_for_check or text
                        }))
                        continue
                    except Exception as e:
                        from pathlib import Path
                        _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[PARSE_EXC] provider={provider_id} text={repr(text)} exc={type(e).__name__}: {e}\n")
                        await websocket.send_text(json.dumps({
                            "type": "parse_error",
                            "run_id": run_id,
                            "provider": provider_id,
                            "error": str(e)
                        }))
                        continue

                    if not parsed:
                        continue

                    tool_name = parsed.get("tool")
                    if not tool_name:
                        from pathlib import Path
                        _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                        with open(_log_path, "a", encoding="utf-8") as _lf:
                            _lf.write(f"[NO_TOOL_NAME] provider={provider_id} parsed={repr(parsed)} text={repr(text)}\n")
                        await websocket.send_text(json.dumps({
                            "type": "final_answer",
                            "run_id": run_id,
                            "provider": provider_id,
                            "text": text_cleaned_for_check or text
                        }))
                    else:
                        params = parsed.get("parameters", {})
                        try:
                            from qpp_daemon.tools.registry import execute_tool
                            result = execute_tool(tool_name, params)
                            from pathlib import Path
                            _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                            executor = self.bound_runs.get(run_id, {}).get("executor")
                            plan_context = ""
                            if executor:
                                step, is_done = executor.record_step_result(result)
                                plan_context = executor.build_step_context()
                                await websocket.send_text(json.dumps({
                                    "type": "plan_update",
                                    "run_id": run_id,
                                    "provider": provider_id,
                                    "plan": executor.plan.to_dict(),
                                }))
                            await websocket.send_text(json.dumps({
                                "type": "tool_result",
                                "run_id": run_id,
                                "provider": provider_id,
                                "tool": tool_name,
                                "result": result
                            }))
                            try:
                                from qpp_daemon.web_brain.prompt_builder import build_prompt as bp
                                next_prompt_packet = bp(
                                    run_id=run_id,
                                    task=f"Tool {tool_name} result: {str(result)[:2000]}",
                                    provider_id=provider_id,
                                    plan_context=plan_context,
                                )
                                if run_id in self.bound_runs:
                                    self.bound_runs[run_id]["nonce"] = next_prompt_packet.get("nonce", "")
                                await asyncio.sleep(0.2)
                                await websocket.send_text(json.dumps({
                                    "type": "inject_prompt",
                                    "run_id": run_id,
                                    "provider": provider_id,
                                    "tool_result": result,
                                    "prompt": next_prompt_packet.get("prompt", ""),
                                    "nonce": next_prompt_packet.get("nonce", ""),
                                }))
                            except Exception:
                                pass
                        except Exception as e:
                            from pathlib import Path
                            _log_path = Path.home() / ".qwen-pp" / "logs" / "ws_traffic.log"
                            with open(_log_path, "a", encoding="utf-8") as _lf:
                                _lf.write(f"[TOOL_ERR] provider={provider_id} tool={tool_name} exc={type(e).__name__}: {e}\n")
                            await websocket.send_text(json.dumps({
                                "type": "tool_error",
                                "run_id": run_id,
                                "provider": provider_id,
                                "tool": tool_name,
                                "error": str(e)
                            }))
                elif msg_type == "heartbeat":
                    run_id = msg.get("runId") or msg.get("run_id")
                    if run_id in self.bound_runs:
                        self.bound_runs[run_id]["last_heartbeat"] = time.time()
                    await websocket.send_text(json.dumps({"type": "heartbeat_ack", "run_id": run_id}))
                else:
                    await websocket.send_text(json.dumps({"echo": msg_data, "timestamp": time.time()}))
            await websocket.close()

        @app.get("/api/runs")
        async def api_runs():
            runs = list_runs()
            return JSONResponse({"runs": runs, "providers": [p.id for p in list_providers()]})

        @app.get("/api/runs/{run_id}")
        async def api_run(run_id: str):
            detail = get_run_detail(run_id)
            if detail is None:
                return JSONResponse({"error": "Not found"}, status_code=status.HTTP_404_NOT_FOUND)
            if run_id in self.bound_runs and "provider" in self.bound_runs[run_id]:
                if not detail.get("provider"):
                    detail["provider"] = self.bound_runs[run_id]["provider"]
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
            doctor = get_doctor_check()
            doctor["supported_providers"] = [p.id for p in list_providers()]
            doctor["provider_details"] = {p.id: {"origins": p.origins, "tos_url": p.tos_url} for p in list_providers()}
            return JSONResponse(doctor)

        @app.get("/api/export/run/{run_id}")
        async def api_export_run(run_id: str, full: bool = False, consent_granted: bool = False):
            if full:
                return JSONResponse(export_run_full(run_id, consent_granted))
            return JSONResponse(export_run_redacted(run_id))

        @app.get("/api/debug_bundle/{run_id}")
        async def api_debug_bundle(run_id: str):
            bundle = export_debug_bundle(run_id)
            if run_id in self.bound_runs:
                bundle["provider"] = self.bound_runs[run_id].get("provider")
            return JSONResponse(bundle)

        @app.get("/api/turns/{run_id}")
        async def api_turns(run_id: str):
            timeline = get_run_timeline(run_id)
            turn_count = len([t for t in timeline if t.get("turn_id")])
            return JSONResponse({"run_id": run_id, "turn_count": turn_count, "events": len(timeline)})

        @app.get("/api/budget/{run_id}")
        async def api_budget(run_id: str):
            timeline = get_run_timeline(run_id)
            event_count = len(timeline)
            budget_warning = event_count > 0.8 * 100
            return JSONResponse({"run_id": run_id, "events": event_count, "budget_warning": budget_warning, "budget_percent": int(event_count / 100 * 100)})

        @app.post("/api/run/cancel")
        async def api_cancel(request: Request):
            body = await request.json()
            run_id = body.get("run_id")
            if run_id in self.bound_runs:
                del self.bound_runs[run_id]
            return JSONResponse({"run_id": run_id, "cancel_requested": True, "status": "CANCELING"})

        @app.get("/api/errors/recovery")
        async def api_recovery():
            return JSONResponse({
                "recovery_hints": {
                    "sandbox_unavailable": "Check docker/podman installation and daemon health.",
                    "approval_denied": "Review the approval request and edit args if needed.",
                    "loop_guard_tripped": "Review repeated errors manually; same args or error occurred multiple times.",
                    "policy_denied": "Hard deny list or unknown tool detected; check policy config.",
                    "provider_mismatch": "Run is bound to a different provider (Qwen vs DeepSeek). Rebind with explicit consent or start new run on desired provider.",
                    "dom_broken": "Selectors may have changed (site update). Run doctor check, manual relay fallback available.",
                }
            })

        self.app = app
        return app

    def run(self, host: str | None = None, port: int | None = None, reload: bool = False) -> None:
        cfg_host = host or self.config.daemon.host
        cfg_port = port or self.config.daemon.port or 8765
        uvicorn.run(self.build_app(), host=cfg_host, port=cfg_port, reload=reload, log_level=self.config.daemon.log_level.lower())
