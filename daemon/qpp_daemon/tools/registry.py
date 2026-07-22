"""Tool registry and execution dispatcher for Qwen-PP."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from qpp_daemon.config.project import ProjectConfig


TOOL_METADATA: dict[str, dict[str, Any]] = {
    "repo.read_file": {
        "name": "repo.read_file",
        "description": "Read file contents from repository",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["file_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "repo.list_files": {
        "name": "repo.list_files",
        "description": "List files in directory",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["file_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "repo.read_range": {
        "name": "repo.read_range",
        "description": "Read a range of lines from a file",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["file_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "repo.search_text": {
        "name": "repo.search_text",
        "description": "Search for a pattern in project files",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["file_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 60,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "repo.apply_patch": {
        "name": "repo.apply_patch",
        "description": "Apply a patch to repository files",
        "risk_level": "high",
        "side_effect": True,
        "side_effects": ["file_modification"],
        "idempotent": False,
        "requires_approval": True,
        "approval_required": True,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": ["patch_application"],
    },
    "git.status": {
        "name": "git.status",
        "description": "Show working tree status",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["git_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "git.diff": {
        "name": "git.diff",
        "description": "Show unstaged diff",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["git_read"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "python.exec": {
        "name": "python.exec",
        "description": "Execute Python code",
        "risk_level": "high",
        "side_effect": "unknown",
        "side_effects": ["code_execution"],
        "idempotent": False,
        "requires_approval": True,
        "approval_required": True,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": ["code_execution"],
    },
    "shell.run": {
        "name": "shell.run",
        "description": "Run a shell command",
        "risk_level": "critical",
        "side_effect": "unknown",
        "side_effects": ["command_execution"],
        "idempotent": False,
        "requires_approval": True,
        "approval_required": True,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": ["arbitrary_execution"],
    },
    "tests.run": {
        "name": "tests.run",
        "description": "Run project tests",
        "risk_level": "medium",
        "side_effect": "unknown",
        "side_effects": ["test_execution"],
        "idempotent": False,
        "requires_approval": True,
        "approval_required": False,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": [],
    },
    "lint.run": {
        "name": "lint.run",
        "description": "Run project linter",
        "risk_level": "medium",
        "side_effect": "unknown",
        "side_effects": ["lint_check"],
        "idempotent": False,
        "requires_approval": True,
        "approval_required": False,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": [],
    },
    "build.run": {
        "name": "build.run",
        "description": "Run project build",
        "risk_level": "medium",
        "side_effect": "unknown",
        "side_effects": ["build_execution"],
        "idempotent": False,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": [],
    },
    "typecheck.run": {
        "name": "typecheck.run",
        "description": "Run project typechecker",
        "risk_level": "medium",
        "side_effect": "unknown",
        "side_effects": ["type_check"],
        "idempotent": False,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 300,
        "sandbox_required": True,
        "dangerous_actions": [],
    },
    "memory.retrieve": {
        "name": "memory.retrieve",
        "description": "Retrieve memories",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["memory_retrieval"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 10,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "memory.recall": {
        "name": "memory.recall",
        "description": "Retrieve memories",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["memory_retrieval"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 10,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "memory.store": {
        "name": "memory.store",
        "description": "Store a memory",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["memory_store"],
        "idempotent": False,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 10,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "memory.forget": {
        "name": "memory.forget",
        "description": "Forget a memory",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["memory_forget"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 10,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "approval.request": {
        "name": "approval.request",
        "description": "Request user approval",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["approval_request"],
        "idempotent": False,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 60,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "artifact.store": {
        "name": "artifact.store",
        "description": "Store an artifact",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["artifact_store"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
    "artifact.get": {
        "name": "artifact.get",
        "description": "Retrieve an artifact",
        "risk_level": "low",
        "side_effect": False,
        "side_effects": ["artifact_get"],
        "idempotent": True,
        "requires_approval": False,
        "approval_required": False,
        "timeout": 30,
        "sandbox_required": False,
        "dangerous_actions": [],
    },
}

DEFAULT_TOOL_DESCRIPTIONS: dict[str, str] = {
    "repo.read_file": "Read file contents. Parameters: {\"path\": \"relative/or/abs/path\"}",
    "repo.list_files": "List files in workspace. Parameters: {\"path\": \".\", \"recursive\": true}",
    "repo.read_range": "Read line range in file. Parameters: {\"path\": \"file.txt\", \"start\": 1, \"end\": 50}",
    "repo.search_text": "Search pattern in codebase. Parameters: {\"pattern\": \"regex_or_string\", \"path\": \".\"}",
    "repo.apply_patch": "Apply unified patch to file. Parameters: {\"path\": \"file.py\", \"patch\": \"diff_str\"}",
    "git.status": "Show git status. Parameters: {}",
    "git.diff": "Show git diff. Parameters: {\"path\": \"optional_file\"}",
    "python.exec": "Execute Python script in sandbox. Parameters: {\"code\": \"python_code_str\"}",
    "shell.run": "Run shell command in sandbox. Parameters: {\"command\": \"shell_cmd_str\"}",
    "tests.run": "Run project tests. Parameters: {\"args\": [\"pytest_args\"]}",
    "lint.run": "Run linter checks. Parameters: {\"args\": []}",
    "build.run": "Run project build step. Parameters: {\"args\": []}",
    "typecheck.run": "Run type checker. Parameters: {\"args\": []}",
    "memory.retrieve": "Search stored memories. Parameters: {\"keyword\": \"query\", \"scope\": \"global\"}",
    "memory.store": "Store a memory entry. Parameters: {\"title\": \"t\", \"content\": \"c\", \"entry_type\": \"fact\"}",
    "memory.forget": "Delete stored memory entry. Parameters: {\"id\": 1}",
    "artifact.store": "Store an artifact. Parameters: {\"content\": \"data\", \"metadata\": {}}",
    "artifact.get": "Retrieve artifact by hash. Parameters: {\"hash\": \"hash_str\"}",
}


def get_default_tools_catalog() -> list[str]:
    catalog = []
    for tool_name, meta in TOOL_METADATA.items():
        desc = DEFAULT_TOOL_DESCRIPTIONS.get(tool_name, meta.get("description", ""))
        catalog.append(f"{tool_name}: {desc}")
    return catalog


def execute_tool(tool_name: str, params: dict[str, Any] | None = None) -> dict[str, Any]:

    params = params or {}

    if tool_name == "repo.read_file":
        path = params.get("path") or params.get("file_path") or ""
        if not path:
            return {"status": "error", "error": "Missing 'path' parameter"}

        target = Path(path)
        if not target.is_absolute():
            import os
            if os.environ.get("QPP_WORKSPACE"):
                base = Path(os.environ["QPP_WORKSPACE"]).resolve()
            else:
                try:
                    cfg = ProjectConfig.load()
                    base = cfg.workspace
                except Exception:
                    base = Path(".").resolve()
            target = (base / target).resolve()

        if not target.exists():
            fallback = Path(path).resolve()
            if fallback.exists():
                target = fallback
            else:
                return {"status": "error", "error": f"File not found: {path}"}

        if not target.is_file():
            return {"status": "error", "error": f"Path is not a file: {path}"}

        try:
            content = target.read_text(encoding="utf-8", errors="replace")
            return {"status": "ok", "content": content, "path": str(target)}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "repo.list_files":
        path = params.get("path") or params.get("directory") or params.get("dir") or "."
        target = Path(path)
        if not target.is_absolute():
            import os
            if os.environ.get("QPP_WORKSPACE"):
                base = Path(os.environ["QPP_WORKSPACE"]).resolve()
            else:
                try:
                    cfg = ProjectConfig.load()
                    base = cfg.workspace
                except Exception:
                    base = Path(".").resolve()
            target = (base / target).resolve()

        if not target.exists():
            fallback = Path(path).resolve()
            if fallback.exists():
                target = fallback
            else:
                return {"status": "error", "error": f"Directory not found: {path}"}

        if not target.is_dir():
            return {"status": "error", "error": f"Path is not a directory: {path}"}

        recursive = bool(params.get("recursive", True))
        include_dirs = bool(params.get("include_dirs", False))
        limit = int(params.get("limit", 1000))
        ignored = {".git", ".venv", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache", ".ruff_cache"}

        try:
            entries = []
            iterator = target.rglob("*") if recursive else target.iterdir()
            for p in sorted(iterator):
                parts = set(p.relative_to(target).parts)
                if parts & ignored:
                    continue
                if p.is_file() or (include_dirs and p.is_dir()):
                    rel = str(p.relative_to(target)).replace("\\", "/")
                    entries.append(rel)
                if len(entries) >= limit:
                    break
            return {"status": "ok", "files": entries, "path": str(target)}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "repo.read_range":
        res = execute_tool("repo.read_file", params)
        if res.get("status") != "ok":
            return res
        content = res.get("content", "")
        lines = content.splitlines(keepends=True)
        start = int(params.get("start", 1))
        end = int(params.get("end", len(lines)))
        start_idx = max(0, start - 1)
        end_idx = min(len(lines), end)
        sliced = "".join(lines[start_idx:end_idx])
        return {"status": "ok", "content": sliced, "path": res.get("path"), "start": start, "end": end}

    elif tool_name == "repo.search_text":
        import re
        import shutil
        import subprocess
        pattern = params.get("pattern", "")
        if not pattern:
            return {"status": "error", "error": "Missing 'pattern' parameter"}
        path_param = params.get("path") or params.get("directory") or params.get("dir") or "."
        target = Path(path_param)
        if not target.is_absolute():
            import os
            if os.environ.get("QPP_WORKSPACE"):
                base = Path(os.environ["QPP_WORKSPACE"]).resolve()
            else:
                try:
                    cfg = ProjectConfig.load()
                    base = cfg.workspace
                except Exception:
                    base = Path(".").resolve()
            target = (base / target).resolve()

        if not target.exists():
            return {"status": "error", "error": f"Path not found: {path_param}"}

        matches = []
        rg_path = shutil.which("rg")
        if rg_path:
            try:
                cmd = [rg_path, "--json", pattern, str(target)]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                import json as _json
                for line in proc.stdout.splitlines():
                    if not line.strip():
                        continue
                    try:
                        data = _json.loads(line)
                        if data.get("type") == "match":
                            m = data["data"]
                            filepath = m["path"]["text"]
                            lineno = m["line_number"]
                            line_text = m["lines"]["text"].rstrip("\r\n")
                            matches.append({"file": filepath, "line": lineno, "text": line_text})
                    except Exception:
                        pass
                return {"status": "ok", "matches": matches[:1000], "count": len(matches)}
            except Exception:
                pass

        try:
            regex = re.compile(pattern)
        except re.error as e:
            return {"status": "error", "error": f"Invalid regex pattern: {e}"}

        ignored = {".git", ".venv", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
        iterator = target.rglob("*") if target.is_dir() else [target]
        for p in sorted(iterator):
            if p.is_dir():
                continue
            if any(part in ignored for part in p.parts):
                continue
            try:
                content = p.read_text(encoding="utf-8", errors="strict")
                for idx, line in enumerate(content.splitlines(), 1):
                    if regex.search(line):
                        rel = str(p.relative_to(target if target.is_dir() else target.parent)).replace("\\", "/")
                        matches.append({"file": rel, "line": idx, "text": line})
                        if len(matches) >= 1000:
                            break
            except (UnicodeDecodeError, PermissionError, OSError):
                continue
            if len(matches) >= 1000:
                break
        return {"status": "ok", "matches": matches, "count": len(matches)}

    elif tool_name == "repo.apply_patch":
        from qpp_daemon.repo_intel.patch_engine import apply_patch
        path = params.get("path") or params.get("file_path") or ""
        patch = params.get("patch", "")
        base_hash = params.get("base_hash")
        target = Path(path)
        if not target.is_absolute():
            import os
            if os.environ.get("QPP_WORKSPACE"):
                base = Path(os.environ["QPP_WORKSPACE"]).resolve()
            else:
                try:
                    cfg = ProjectConfig.load()
                    base = cfg.workspace
                except Exception:
                    base = Path(".").resolve()
            target = (base / target).resolve()
        return apply_patch(target, patch, base_hash=base_hash)

    elif tool_name == "git.status":
        import os
        import subprocess
        if os.environ.get("QPP_WORKSPACE"):
            base = Path(os.environ["QPP_WORKSPACE"]).resolve()
        else:
            try:
                cfg = ProjectConfig.load()
                base = cfg.workspace
            except Exception:
                base = Path(".").resolve()
        try:
            proc = subprocess.run(["git", "status", "--porcelain"], cwd=str(base), capture_output=True, text=True, check=False)
            entries = []
            for line in proc.stdout.splitlines():
                if len(line) >= 3:
                    status_code = line[:2]
                    filepath = line[3:]
                    entries.append({"status": status_code.strip(), "file": filepath})
            return {"status": "ok", "entries": entries, "raw": proc.stdout}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "git.diff":
        import os
        import subprocess
        if os.environ.get("QPP_WORKSPACE"):
            base = Path(os.environ["QPP_WORKSPACE"]).resolve()
        else:
            try:
                cfg = ProjectConfig.load()
                base = cfg.workspace
            except Exception:
                base = Path(".").resolve()
        try:
            args = ["git", "diff"]
            path_arg = params.get("path")
            if path_arg:
                args.append(str(path_arg))
            proc = subprocess.run(args, cwd=str(base), capture_output=True, text=True, check=False)
            return {"status": "ok", "diff": proc.stdout}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "python.exec":
        return {
            "status": "error",
            "message": "Execution requires sandbox which is not available. Enable local fallback with explicit approval.",
        }

    elif tool_name == "shell.run":
        return {
            "status": "error",
            "message": "Shell execution requires sandbox which is not available. Enable local fallback with explicit approval.",
        }

    elif tool_name in ("tests.run", "lint.run", "build.run", "typecheck.run"):
        from qpp_daemon.verification.engine import verify
        args = params.get("args", [])
        if isinstance(args, str):
            args = [args]
        report = verify(tool_name, args=args)
        return report.__dict__

    elif tool_name in ("memory.retrieve", "memory.recall"):
        from qpp_daemon.memory.search import retrieve as mem_retrieve
        from qpp_daemon.memory.store import retrieve as mem_get_by_id
        entry_id = params.get("id") or params.get("entry_id")
        if entry_id is not None:
            try:
                entry = mem_get_by_id(int(entry_id))
                if entry:
                    return {"status": "ok", "entries": [entry.to_dict() if hasattr(entry, "to_dict") else entry.__dict__]}
                return {"status": "ok", "entries": []}
            except Exception as exc:
                return {"status": "error", "error": str(exc)}
        keyword = params.get("keyword") or params.get("query") or params.get("q") or ""
        scope = params.get("scope_filter") or params.get("scope") or "global"
        max_results = int(params.get("max_results", 5))
        try:
            entries = mem_retrieve(keyword, scope_filter=scope, max_results=max_results)
            return {"status": "ok", "entries": [e.to_dict() if hasattr(e, "to_dict") else e.__dict__ for e in entries]}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "memory.store":
        from qpp_daemon.memory.store import store as mem_store
        from qpp_daemon.memory.model import MemoryEntry
        try:
            entry = MemoryEntry(
                entry_type=params.get("entry_type", "fact"),
                scope=params.get("scope", "global"),
                title=params.get("title", ""),
                content=params.get("content", ""),
                confidence=float(params.get("confidence", 1.0)),
                source=params.get("source", "user"),
                tags=params.get("tags", []),
                pinned=bool(params.get("pinned", False)),
            )
            stored = mem_store(entry)
            return {"status": "ok", "entry": stored.to_dict() if hasattr(stored, "to_dict") else stored.__dict__}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "memory.forget":
        from qpp_daemon.memory.store import forget as mem_forget
        entry_id = params.get("id") or params.get("entry_id")
        if entry_id is None:
            return {"status": "error", "error": "Missing 'id' parameter"}
        try:
            success = mem_forget(int(entry_id))
            return {"status": "ok", "forgotten": success, "id": int(entry_id)}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "approval.request":
        import uuid
        approval_id = params.get("approval_id") or f"apr-{uuid.uuid4().hex[:8]}"
        return {
            "status": "ok",
            "approval_id": approval_id,
            "message": "Dummy approval requested (stub).",
            "tool": params.get("tool", ""),
            "args": params.get("args", {}),
        }

    elif tool_name == "artifact.store":
        from qpp_daemon.artifacts.store import store_artifact
        content = params.get("content", "")
        if isinstance(content, str):
            content_bytes = content.encode("utf-8")
        elif isinstance(content, bytes):
            content_bytes = content
        else:
            content_bytes = str(content).encode("utf-8")
        metadata = params.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {"info": str(metadata)}
        try:
            h = store_artifact(content_bytes, metadata)
            return {"status": "ok", "hash": h, "size": len(content_bytes)}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    elif tool_name == "artifact.get":
        from qpp_daemon.artifacts.store import get_artifact
        h = params.get("hash") or params.get("id") or ""
        if not h:
            return {"status": "error", "error": "Missing 'hash' parameter"}
        try:
            content_bytes = get_artifact(str(h))
            if content_bytes is None:
                return {"status": "error", "error": f"Artifact not found: {h}"}
            try:
                content_str = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                import base64
                content_str = base64.b64encode(content_bytes).decode("ascii")
            return {"status": "ok", "hash": h, "content": content_str}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    else:
        raise ValueError(f"Unknown tool: {tool_name}")
