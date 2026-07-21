"""Skills runtime: budget enforcement, allowed_tools, selection UI."""
from __future__ import annotations

from daemon.qpp_daemon.skills.manifest import SkillManifest, SkillManifestError


class SkillDisallowedToolError(SkillManifestError):
    code = "DisallowedTool"
    user_message = "Execution attempted with disallowed tool."


class SkillBudgetExceededError(SkillManifestError):
    code = "BudgetExceeded"
    user_message = "Skill turn budget exceeded."


class SkillRuntime:
    def __init__(self, manifest: SkillManifest, turns_used_so_far: int = 0, global_max_turns: int = 10):
        self.manifest = manifest
        self.turns_used = turns_used_so_far
        self.global_max_turns = global_max_turns

    def effective_max_turns(self) -> int:
        return min(self.manifest.max_turns, self.global_max_turns - self.turns_used)

    def enforce_allowed_tools(self, proposed_tools: list[str]) -> list[str]:
        disallowed = [t for t in proposed_tools if t not in self.manifest.allowed_tools]
        if disallowed:
            raise SkillDisallowedToolError(f"Disallowed tools for skill {self.manifest.name}: {disallowed}")
        return [t for t in proposed_tools if t in self.manifest.allowed_tools]

    def enforce_budget(self) -> bool:
        return self.turns_used < self.effective_max_turns()

    def selection_ui_data(self) -> dict:
        return {
            "name": self.manifest.name,
            "description": self.manifest.description,
            "risk": self.manifest.risk_level,
            "allowed_tools": self.manifest.allowed_tools,
            "max_turns": self.manifest.max_turns,
            "default_verification": self.manifest.verification,
        }
