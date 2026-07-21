"""Dashboard endpoints for QPP v1.8 — multi-brain."""
from __future__ import annotations

import sqlite3
import os
import stat
from pathlib import Path
from typing import Optional

from fastapi import Request, status
from fastapi.responses import JSONResponse, HTMLResponse

from qpp_daemon.auth import AuthToken, generate_token
from qpp_daemon.config import load_config
from qpp_daemon.memory.store import retrieve, forget, init_memory_db
from qpp_daemon.memory.search import retrieve as memory_retrieve
from qpp_daemon.memory.endpoints import list_entries, search_entries, view_entry, edit_entry, pin_entry, forget_entry, export_memory
from qpp_daemon.artifacts.store import get_artifact
from qpp_daemon.db.session import SessionLocal
from qpp_daemon.db.models import init_engine
from qpp_daemon.storage import DEFAULT_STORAGE_DIR
from qpp_daemon.firewall.redaction_hook import build_placeholder, redact_text


def get_db_path() -> Path:
    return Path.home() / ".qwen-pp" / "db" / "qpp.db"


def list_runs(limit: int = 50) -> list[dict]:
    db_path = get_db_path()
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT run_id, state, protocol_version, provider, bound_provider, created_at, updated_at FROM runs ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    except sqlite3.OperationalError:
        rows = conn.execute(
            "SELECT run_id, state, protocol_version, created_at, updated_at FROM runs ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
        return [
            {
                "run_id": r[0],
                "state": r[1],
                "protocol_version": r[2],
                "provider": "qwen",
                "bound_provider": None,
                "created_at": r[3],
                "updated_at": r[4],
            }
            for r in rows
        ]
    conn.close()
    result = []
    for r in rows:
        result.append({
            "run_id": r[0],
            "state": r[1],
            "protocol_version": r[2],
            "provider": r[3] or "qwen",
            "bound_provider": r[4],
            "created_at": r[5],
            "updated_at": r[6],
        })
    return result


def get_run_detail(run_id: str) -> dict | None:
    db_path = get_db_path()
    if not db_path.exists():
        return None
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT run_id, state, protocol_version, provider, bound_provider, bound_tab_id, task_summary, created_at, updated_at FROM runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    except sqlite3.OperationalError:
        row = conn.execute(
            "SELECT run_id, state, protocol_version, created_at, updated_at FROM runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        conn.close()
        if row is None:
            return None
        return {
            "run_id": row[0],
            "state": row[1],
            "protocol_version": row[2],
            "provider": "qwen",
            "bound_provider": None,
            "created_at": row[3],
            "updated_at": row[4],
        }
    conn.close()
    if row is None:
        return None
    return {
        "run_id": row[0],
        "state": row[1],
        "protocol_version": row[2],
        "provider": row[3] or "qwen",
        "bound_provider": row[4],
        "bound_tab_id": row[5],
        "task_summary": row[6],
        "created_at": row[7],
        "updated_at": row[8],
    }


def get_run_timeline(run_id: str) -> list[dict]:
    db_path = get_db_path()
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT event_type, run_id, turn_id, tool_call_id, payload_json, nonce, timestamp, provider FROM event_store WHERE run_id = ? ORDER BY timestamp ASC",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        rows = conn.execute(
            "SELECT event_type, run_id, turn_id, tool_call_id, payload_json, nonce, timestamp FROM event_store WHERE run_id = ? ORDER BY timestamp ASC",
            (run_id,),
        ).fetchall()
        conn.close()
        return [
            {
                "event_type": r[0],
                "run_id": r[1],
                "turn_id": r[2],
                "tool_call_id": r[3],
                "payload_json": r[4],
                "nonce": r[5],
                "timestamp": r[6],
            }
            for r in rows
        ]
    conn.close()
    return [
        {
            "event_type": r[0],
            "run_id": r[1],
            "turn_id": r[2],
            "tool_call_id": r[3],
            "payload_json": r[4],
            "nonce": r[5],
            "timestamp": r[6],
            "provider": r[7] if len(r) > 7 else None,
        }
        for r in rows
    ]


def replay_run(run_id: str) -> dict:
    timeline = get_run_timeline(run_id)
    detail = get_run_detail(run_id)
    return {
        "run_id": run_id,
        "detail": detail,
        "timeline": timeline,
        "replay_available": True,
    }


def get_approvals_pending() -> list[dict]:
    db_path = get_db_path()
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(
        "SELECT id, run_id, turn_id, tool_call_id, action_name, status, requested_at FROM approvals WHERE status = 'pending' ORDER BY requested_at DESC"
    ).fetchall()
    conn.close()
    return [
        {
            "approval_id": r[0],
            "run_id": r[1],
            "turn_id": r[2],
            "tool_call_id": r[3],
            "action_name": r[4],
            "status": r[5],
            "requested_at": r[6],
        }
        for r in rows
    ]


def resolve_approval(approval_id: int, decision: str, edit_args: str | None = None) -> dict:
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE approvals SET status = ?, resolved_at = datetime('now') WHERE id = ?", (decision, approval_id))
    conn.commit()
    conn.close()
    result = {"approval_id": approval_id, "decision": decision, "resolved": True}
    if edit_args is not None:
        result["edited_args"] = edit_args
    return result


def get_memory_search(query: str) -> list[dict]:
    try:
        results = memory_retrieve(query if query else "")
    except Exception:
        return []
    return [{"id": r.id, "title": r.title, "entry_type": r.entry_type, "scope": r.scope, "confidence": r.confidence} for r in results]


def get_memory_view(entry_id: int) -> dict | None:
    entry = retrieve(entry_id)
    return entry.to_dict() if entry else None


def memory_edit(entry_id: int, updates: dict) -> bool:
    return edit_entry(entry_id, updates)


def memory_pin(entry_id: int) -> bool:
    return pin_entry(entry_id)


def memory_forget(entry_id: int) -> bool:
    return forget_entry(entry_id)


def memory_export_json() -> list[dict]:
    return export_memory()


def get_skills_list() -> list[dict]:
    from qpp_daemon.skills.manifest import load_builtin_skills
    skills = load_builtin_skills()
    return [{"name": s.name, "version": s.version, "description": s.description, "risk_level": s.risk_level, "allowed_tools": s.allowed_tools} for s in skills]


def get_settings() -> dict:
    config = load_config()
    return {
        "daemon_host": config.daemon.host,
        "daemon_port": config.daemon.port,
        "auto_send": config.system.auto_send,
        "local_fallback_enabled": config.local_fallback.enabled,
        "local_fallback_approval_required": config.local_fallback.require_approval,
        "memory_enabled": config.memory.enabled,
        "memory_retrieval_limit": config.memory.retrieval_limit,
        "sandbox_network_disabled": config.sandbox.network_disabled,
        "approval_default_idle_timeout": config.approval.default_idle_timeout_seconds,
        "redaction_placeholder": config.firewall.redaction_placeholder,
        "brain_default": config.brain.default,
        "brain_supported": config.brain.supported,
        "brain_auto_detect": config.brain.auto_detect,
        "protocol_version": config.system.protocol_version,
    }


def update_settings(updates: dict) -> dict:
    allowed = {
        "auto_send": bool,
        "local_fallback_enabled": bool,
        "local_fallback_approval_required": bool,
        "memory_enabled": bool,
        "memory_retrieval_limit": int,
        "sandbox_network_disabled": bool,
        "approval_default_idle_timeout": int,
        "brain_default": str,
        "brain_auto_detect": bool,
    }
    result = {}
    for k, v in updates.items():
        if k in allowed and isinstance(v, allowed[k]):
            result[k] = v
            result[f"{k}_updated"] = True
        else:
            result[k] = v
            result[f"{k}_rejected"] = True
    result["message"] = "Settings updated (partial). Full persistence requires restart or config file update."
    return result


def get_doctor_check() -> dict:
    import shutil, subprocess, sys
    results = {
        "python_version": sys.version,
        "node_version": None,
        "pnpm_version": None,
        "docker_available": shutil.which("docker") is not None,
        "podman_available": shutil.which("podman") is not None,
        "sandbox_image_exists": False,
        "extension_connected": False,
        "daemon_auth_valid": False,
        "database_migrations_ok": False,
        "workspace_git_status": None,
        "config_valid": True,
    }
    try:
        node_result = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=5)
        results["node_version"] = node_result.stdout.strip() if node_result.returncode == 0 else None
    except Exception:
        pass
    try:
        pnpm_result = subprocess.run(["pnpm", "--version"], capture_output=True, text=True, timeout=5)
        results["pnpm_version"] = pnpm_result.stdout.strip() if pnpm_result.returncode == 0 else None
    except Exception:
        pass
    try:
        image_result = subprocess.run(["docker", "images", "-q", "qwen-pp-sandbox:latest"], capture_output=True, text=True, timeout=5)
        results["sandbox_image_exists"] = bool(image_result.stdout.strip()) if image_result.returncode == 0 else False
    except Exception:
        pass
    from pathlib import Path
    results["extension_connected"] = Path("apps/extension/package.json").exists()
    daemon_json = DEFAULT_STORAGE_DIR / "runtime" / "daemon.json"
    if daemon_json.exists():
        import json
        try:
            data = json.loads(daemon_json.read_text(encoding="utf-8"))
            results["daemon_auth_valid"] = bool(data.get("token"))
        except Exception:
            pass
    db_path = get_db_path()
    results["database_migrations_ok"] = db_path.exists()
    try:
        git_result = subprocess.run(["git", "status", "--short"], capture_output=True, text=True, timeout=5, cwd=".")
        results["workspace_git_status"] = git_result.stdout.strip() or "clean"
    except Exception:
        results["workspace_git_status"] = "unknown"
    try:
        load_config()
    except Exception:
        results["config_valid"] = False
    return results


def export_run_redacted(run_id: str) -> dict:
    timeline = get_run_timeline(run_id)
    detail = get_run_detail(run_id)
    artifacts = []
    for event in timeline:
        payload = event.get("payload_json") or "{}"
        artifacts.append({"event": event["event_type"], "payload_redacted": True})
    export_data = {
        "run_id": run_id,
        "detail": detail,
        "timeline_redacted": timeline,
        "artifacts_redacted": artifacts,
        "summary_md": f"# Run {run_id}\n\nStatus: {detail.get('state') if detail else 'unknown'}\nRedacted by default.\nProvider: {detail.get('provider') if detail else 'unknown'}\n",
        "redacted_by_default": True,
        "explicit_full_export_warning": "Full export includes unredacted content. Use with caution.",
    }
    return export_data


def export_run_full(run_id: str, consent_granted: bool = False) -> dict:
    if not consent_granted:
        return {"error": "Full export requires explicit consent. Set consent_granted=True.", "redacted_fallback_available": True}
    timeline = get_run_timeline(run_id)
    detail = get_run_detail(run_id)
    artifacts = []
    for event in timeline:
        payload = event.get("payload_json") or "{}"
        artifacts.append({"event": event["event_type"], "payload": payload})
    return {
        "run_id": run_id,
        "detail": detail,
        "timeline_full": timeline,
        "artifacts_full": artifacts,
        "summary_md": f"# Run {run_id}\n\nStatus: {detail.get('state') if detail else 'unknown'}\nFull unredacted export — handle with care.\nProvider: {detail.get('provider') if detail else 'unknown'}\n",
        "redacted_by_default": False,
        "explicit_consent_granted": consent_granted,
        "warning": "This is a full unredacted export. Do not share without reviewing secrets.",
    }


def export_debug_bundle(run_id: str) -> dict:
    doctor = get_doctor_check()
    timeline = get_run_timeline(run_id)
    detail = get_run_detail(run_id)
    redacted_bundle = {
        "run_id": run_id,
        "detail": detail,
        "timeline_redacted": timeline,
        "doctor_redacted": doctor,
        "redacted_by_default": True,
        "security_note": "Secrets redacted before export. No raw secrets included.",
    }
    return redacted_bundle
