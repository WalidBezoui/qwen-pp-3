"""Load project-level .qpp.yaml for verification commands."""
from __future__ import annotations

import os
from pathlib import Path

import yaml


class ProjectConfigError(Exception):
    code = "ProjectConfigError"
    user_message = "Project configuration error."
    recovery_hint = "Check .qpp.yaml in project root."


class ProjectConfig:
    def __init__(self, data: dict):
        self.raw = data
        self.commands = data.get("commands", {})
        self.workspace = Path(data.get("workspace", ".")).resolve()
        self.sandbox_enabled = data.get("sandbox", {}).get("enabled", False)
        self.local_fallback = data.get("local_fallback", {"enabled": False, "require_approval": True})

    @classmethod
    def load(cls, path: Path | None = None) -> "ProjectConfig":
        if path is None:
            path = Path(".qpp.yaml")
        if not path.exists():
            # If missing, return empty config (not destructive)
            return cls({})
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return cls(data)
        except Exception as exc:
            raise ProjectConfigError(f"Failed to load {path}: {exc}") from exc

    def get_command(self, name: str) -> str | None:
        return self.commands.get(name)
