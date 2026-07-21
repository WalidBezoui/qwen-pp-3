"""Policy engine for Qwen-PP v1.7.

Source of truth: tool metadata (from skills/tool definitions) defines approval defaults.
Policy config supports:
- overrides (explicit overrides of defaults)
- deny list (hard deny list overrides metadata)

Rules:
- Hard deny list overrides tool metadata.
- Unknown tool metadata fails closed (requires approval by default, but if no metadata found, fail closed = deny/reject by default or require approval? User says "Unknown tool metadata must fail closed" - this means deny by default / require approval and treat as dangerous).
- Unknown side_effect requires approval.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Any

from daemon.qpp_daemon.config import load_config, Config, PolicyConfig, ApprovalConfig
from daemon.qpp_daemon.skills.manifest import SkillManifest, DEFAULT_ALLOWED_TOOLS, UnknownToolError, DisallowedToolError

logger = logging.getLogger(__name__)

# Hard deny list from config (must override everything)
DEFAULT_HARD_DENY_LIST = {
    "unknown_tool",
    "invalid_schema",
    "nonce_mismatch",
    "missing_policy_metadata",
}


class PolicyError(Exception):
    code = "PolicyError"
    user_message = "Policy violation."
    recovery_hint = "Check policy config and tool metadata."

    def __init__(self, detail: str, code: str = "PolicyError"):
        self.detail = detail
        self.code = code
        super().__init__(detail)


class PolicyDeniedError(PolicyError):
    code = "PolicyDenied"
    user_message = "Action denied by policy."


class UnknownToolPolicyError(PolicyError):
    code = "UnknownToolPolicy"
    user_message = "Unknown tool: no metadata available."


class UnknownSideEffectError(PolicyError):
    code = "UnknownSideEffect"
    user_message = "Unknown side effect requires approval."


class PolicyDecisionEvent:
    """Policy decision event (for audit logging)."""
    def __init__(self, decision: str, reason: str, details: dict):
        self.decision = decision  # "allow", "deny", "require_approval"
        self.reason = reason
        self.details = details
        self.timestamp = __import__("datetime").datetime.utcnow().isoformat()

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "reason": self.reason,
            "details": self.details,
            "timestamp": self.timestamp,
        }


class PolicyEngine:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or load_config()
        self.hard_denies: set[str] = set(self.config.policy.hard_denies or [])
        # If config hard_denies is empty, use default
        if not self.hard_denies:
            self.hard_denies = DEFAULT_HARD_DENY_LIST.copy()
        # Overrides from config
        self.overrides: dict[str, dict] = self.config.policy.overrides if hasattr(self.config.policy, "overrides") else {}
        # Source of truth: tool metadata (we load from skills/manifests or a metadata registry)
        # For this minimal engine, we assume tool metadata is passed in or loaded from a registry.
        self.tool_metadata_registry = self.config.skills.builtin_path or {}

    def get_tool_metadata(self, tool_name: str) -> Optional[dict]:
        """Retrieve metadata for a tool from registry/skills/manifests.
        Returns None if unknown (fail-closed)."""
        # Try to find in skills manifest
        from daemon.qpp_daemon.skills.manifest import get_skill_by_name
        # If tool_name matches a skill name
        skill = get_skill_by_name(tool_name)
        if skill:
            return {
                "name": skill.name,
                "approval_required": skill.approval.get("required", False),
                "dangerous_actions": skill.approval.get("dangerous_actions", []),
                "allowed_tools": skill.allowed_tools,
                "risk_level": skill.risk_level,
                "side_effects": skill.side_effects,
            }
        # Try built-in tool definitions (simplified lookup)
        # For v1.7, we use a minimal registry based on known tool names
        known_metadata = {
            "tests.run": {"approval_required": False, "dangerous_actions": [], "side_effects": ["test_execution"]},
            "lint.run": {"approval_required": False, "dangerous_actions": [], "side_effects": ["lint_check"]},
            "repo.read_file": {"approval_required": False, "dangerous_actions": [], "side_effects": ["file_read"]},
            "repo.apply_patch": {"approval_required": True, "dangerous_actions": ["patch_application"], "side_effects": ["file_modification"]},
            "build.run": {"approval_required": False, "dangerous_actions": [], "side_effects": ["build_execution"]},
            "typecheck.run": {"approval_required": False, "dangerous_actions": [], "side_effects": ["type_check"]},
            "shell.run": {"approval_required": True, "dangerous_actions": ["arbitrary_execution"], "side_effects": ["command_execution"]},
            "approval.request": {"approval_required": False, "dangerous_actions": [], "side_effects": ["approval_request"]},
            "memory.recall": {"approval_required": False, "dangerous_actions": [], "side_effects": ["memory_retrieval"]},
        }
        if tool_name in known_metadata:
            return known_metadata[tool_name]
        # Unknown tool -> fail closed (None)
        return None

    def check_hard_deny(self, tool_name: str, metadata: Optional[dict]) -> bool:
        """Hard deny list overrides everything. If tool is in deny list, deny."""
        if tool_name in self.hard_denies:
            return True
        # Also deny if metadata indicates it's explicitly disallowed
        if metadata and metadata.get("disallowed", False):
            return True
        return False

    def check_unknown_tool_fail_closed(self, metadata: Optional[dict]) -> bool:
        """If metadata is None (unknown tool), fail closed = deny/reject or require approval."""
        if metadata is None:
            return True
        return False

    def check_approval_default(self, metadata: Optional[dict], args: Optional[list] = None) -> bool:
        """Determine if approval is required based on metadata and args."""
        if metadata is None:
            # Unknown tool: fail closed -> approval required by default
            return True
        # Check overrides from config
        tool_name = metadata.get("name", "")
        if tool_name in self.overrides:
            override = self.overrides[tool_name]
            if "approval_required" in override:
                return bool(override["approval_required"])
        # Source of truth: metadata
        approval_required = metadata.get("approval_required", False)
        # Dangerous actions always require approval
        dangerous_actions = metadata.get("dangerous_actions", [])
        if dangerous_actions:
            approval_required = True
        return approval_required

    def check_side_effect(self, metadata: Optional[dict], side_effect: Optional[str] = None) -> bool:
        """Unknown side_effect requires approval. If side_effect is provided and not in metadata, require approval."""
        if metadata is None:
            return True  # Unknown tool -> any side effect is unknown
        known_side_effects = metadata.get("side_effects", [])
        if side_effect is not None:
            if side_effect not in known_side_effects:
                return True  # Unknown side effect requires approval
        return False

    def evaluate_policy(
        self,
        tool_name: str,
        args: Optional[list] = None,
        side_effect: Optional[str] = None,
        diff_preview: Optional[str] = None,
        command_preview: Optional[str] = None,
    ) -> dict:
        """Evaluate policy for a tool call and return decision.

        Returns dict with keys:
        - decision: "allow" | "deny" | "require_approval"
        - reason: str
        - event: PolicyDecisionEvent
        - approval_required: bool
        - risk_level: str
        - metadata_available: bool
        """
        metadata = self.get_tool_metadata(tool_name)
        event = PolicyDecisionEvent(
            decision="deny",
            reason="Initial evaluation",
            details={"tool": tool_name, "args": args, "side_effect": side_effect},
        )

        # Hard deny list overrides everything
        if self.check_hard_deny(tool_name, metadata):
            event.decision = "deny"
            event.reason = f"Hard deny list: tool '{tool_name}' is denied by policy config."
            event.details["hard_denied"] = True
            return {
                "decision": "deny",
                "reason": event.reason,
                "event": event,
                "approval_required": False,
                "risk_level": "high",
                "metadata_available": metadata is not None,
            }

        # Unknown tool metadata -> fail closed
        if self.check_unknown_tool_fail_closed(metadata):
            event.decision = "require_approval"
            event.reason = f"Unknown tool metadata for '{tool_name}': fail-closed requires approval."
            event.details["fail_closed"] = True
            return {
                "decision": "require_approval",
                "reason": event.reason,
                "event": event,
                "approval_required": True,
                "risk_level": "critical",
                "metadata_available": False,
            }

        # Unknown side_effect requires approval
        unknown_side = self.check_side_effect(metadata, side_effect)
        if unknown_side:
            event.decision = "require_approval"
            event.reason = f"Unknown side effect '{side_effect}' for tool '{tool_name}' requires approval."
            event.details["unknown_side_effect"] = side_effect
            return {
                "decision": "require_approval",
                "reason": event.reason,
                "event": event,
                "approval_required": True,
                "risk_level": metadata.get("risk_level", "high") if metadata else "high",
                "metadata_available": True,
            }

        # Approval default from metadata
        approval_req = self.check_approval_default(metadata, args)
        if approval_req:
            event.decision = "require_approval"
            event.reason = f"Tool '{tool_name}' requires approval per metadata (approval_required=True)."
            event.details["approval_default"] = True
            event.details["dangerous_actions"] = metadata.get("dangerous_actions", [])
            return {
                "decision": "require_approval",
                "reason": event.reason,
                "event": event,
                "approval_required": True,
                "risk_level": metadata.get("risk_level", "low") if metadata else "low",
                "metadata_available": True,
            }

        # Allow
        event.decision = "allow"
        event.reason = f"Tool '{tool_name}' allowed by policy (approval not required, no unknown side effects, not denied)."
        event.details["allowed"] = True
        return {
            "decision": "allow",
            "reason": event.reason,
            "event": event,
            "approval_required": False,
            "risk_level": metadata.get("risk_level", "low") if metadata else "low",
            "metadata_available": True,
        }
