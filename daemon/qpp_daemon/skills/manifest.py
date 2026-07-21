"""Skill manifest schema, validation, and loader for Phase 4."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

# Safe variables allowed in prompt templates
SAFE_TEMPLATE_VARS = {
    "task",
    "project_context",
    "memory_context",
    "tool_catalog",
    "safety_rules",
}

# Default allowed tools (used for validation reference) — includes deny-list entries so they can be explicitly rejected as disallowed
DEFAULT_ALLOWED_TOOLS = {
    "tests.run",
    "lint.run",
    "repo.read_file",
    "repo.list_files",
    "repo.read_range",
    "repo.search_text",
    "repo.apply_patch",
    "git.status",
    "git.diff",
    "python.exec",
    "shell.run",
    "memory.retrieve",
    "memory.recall",
    "memory.store",
    "memory.forget",
    "approval.request",
    "artifact.store",
    "artifact.get",
    "build.run",
    "typecheck.run",
    "unknown_tool",
    "invalid_schema",
    "nonce_mismatch",
    "missing_policy_metadata",
}


class SkillManifestError(Exception):
    code = "SkillManifestError"
    user_message = "Invalid skill manifest."
    recovery_hint = "Check skill YAML for required fields and allowed references."


class UnknownToolError(SkillManifestError):
    code = "UnknownTool"
    user_message = "Skill references unknown tool."


class DisallowedToolError(SkillManifestError):
    code = "DisallowedTool"
    user_message = "Skill references disallowed tool."


class UnsafeTemplateError(SkillManifestError):
    code = "UnsafeTemplate"
    user_message = "Skill prompt contains unsafe template variables."


class SkillManifest:
    def __init__(self, data: dict, source_path: Path | None = None):
        self.source_path = source_path
        self.raw = data
        # Required fields
        self.name: str = self._require_str("name")
        self.version: str = self._require_str("version")
        self.description: str = self._require_str("description")
        self.risk_level: str = data.get("risk_level", "low")
        self.mode: str = data.get("mode", "manual")
        self.max_turns: int = data.get("max_turns", 5)
        self.allowed_tools: list[str] = data.get("allowed_tools", [])
        self.verification: dict = data.get("verification", {})
        self.approval: dict = data.get("approval", {"required": False, "dangerous_actions": []})
        self.side_effects: list[str] = data.get("side_effects", [])
        self.memory: dict = data.get("memory", {"enabled": False, "retrieval_limit": 5})
        self.prompt: str = self._require_str("prompt")
        # Derived fields
        self.prompt_template = self.prompt

    def _require_str(self, key: str) -> str:
        value = self.raw.get(key)
        if value is None or value == "":
            raise SkillManifestError(f"Missing required field: {key}")
        if not isinstance(value, str):
            raise SkillManifestError(f"Field {key} must be a string.")
        return value

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "risk_level": self.risk_level,
            "mode": self.mode,
            "max_turns": self.max_turns,
            "allowed_tools": self.allowed_tools,
            "verification": self.verification,
            "approval": self.approval,
            "memory": self.memory,
            "side_effects": self.side_effects,
            "prompt": self.prompt,
        }


def validate_skill(manifest: SkillManifest, known_tools: set[str] | None = None) -> SkillManifest:
    """Strict validation against schema and tool references."""
    known = known_tools or DEFAULT_ALLOWED_TOOLS
    # Unknown tool rejection
    for tool in manifest.allowed_tools:
        if tool not in known:
            raise UnknownToolError(f"Unknown tool referenced: {tool}")
    # Reject disallowed tools (hard deny list)
    deny_list = {
        "unknown_tool",
        "invalid_schema",
        "nonce_mismatch",
        "missing_policy_metadata",
    }
    for tool in manifest.allowed_tools:
        if tool in deny_list:
            raise DisallowedToolError(f"Disallowed tool referenced: {tool}")
    # Mode validation
    if manifest.mode not in ("manual", "auto", "semi"):
        raise SkillManifestError(f"Invalid mode: {manifest.mode}")
    # Max turns must be positive
    if not isinstance(manifest.max_turns, int) or manifest.max_turns < 1:
        raise SkillManifestError(f"max_turns must be positive integer, got {manifest.max_turns}")
    # Prompt safe variables only
    # Find any curly-brace variables that are not safe
    variables = re.findall(r"\{([a-z_]+)\}", manifest.prompt_template)
    for var in variables:
        if var not in SAFE_TEMPLATE_VARS:
            raise UnsafeTemplateError(f"Unsafe template variable: {{{var}}}")
    # Risk level check
    if manifest.risk_level not in ("low", "medium", "high", "critical"):
        raise SkillManifestError(f"Invalid risk_level: {manifest.risk_level}")
    # Budget tightening: skill max_turns must be <= global max (validated externally)
    return manifest


def load_builtin_skills(path: Path | None = None) -> list[SkillManifest]:
    skills: list[SkillManifest] = []
    if path is None:
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        path = repo_root / "skills" / "builtin"
    if not path.exists():
        return skills
    for file_path in path.glob("*.yaml"):
        data = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
        skills.append(SkillManifest(data, file_path))
    return skills


def load_custom_skills(path: Path = Path.home() / ".qwen-pp" / "skills") -> list[SkillManifest]:
    skills: list[SkillManifest] = []
    if not path.exists():
        return skills
    for file_path in path.glob("*.yaml"):
        data = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
        skills.append(SkillManifest(data, file_path))
    return skills


def get_skill_by_name(name: str, builtin_path: Path | None = None, custom_path: Path = Path.home() / ".qwen-pp" / "skills") -> SkillManifest | None:
    for skill in load_builtin_skills(builtin_path):
        if skill.name == name:
            return skill
    for skill in load_custom_skills(custom_path):
        if skill.name == name:
            return skill
    return None
