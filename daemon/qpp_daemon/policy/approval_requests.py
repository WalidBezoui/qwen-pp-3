"""Approval request objects and timeout management (v1.7)."""
from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Optional, Any


class ApprovalRequest:
    """Approval request object (as specified in Phase 7 requirements)."""
    def __init__(
        self,
        approval_id: Optional[str] = None,
        run_id: str = "",
        tool_call_id: str = "",
        tool: str = "",
        args_preview: str = "",
        risk_level: str = "low",
        diff_preview: Optional[str] = None,
        command_preview: Optional[str] = None,
        reason: str = "",
        timeout_seconds: int = 1800,
    ):
        self.approval_id = approval_id or str(uuid.uuid4())[:8]
        self.run_id = run_id
        self.tool_call_id = tool_call_id
        self.tool = tool
        self.args_preview = args_preview
        self.risk_level = risk_level
        self.diff_preview = diff_preview
        self.command_preview = command_preview
        self.reason = reason
        self.created_at = datetime.utcnow().isoformat()
        self.timeout_seconds = timeout_seconds
        self.resolved_at: Optional[str] = None
        self.status: str = "pending"  # pending, allowed, rejected, edited, timeout
        self.user_choice: Optional[str] = None
        self.edit_args_preview: Optional[str] = None
        self.edit_applied: bool = False
        self.edit_validation_result: Optional[dict] = None

    def is_expired(self) -> bool:
        created_dt = datetime.fromisoformat(self.created_at)
        now = datetime.utcnow()
        delta = (now - created_dt).total_seconds()
        return delta > self.timeout_seconds

    def apply_timeout(self) -> None:
        if self.status == "pending" and self.is_expired():
            self.status = "timeout"
            self.resolved_at = datetime.utcnow().isoformat()

    def to_dict(self) -> dict:
        return {
            "approval_id": self.approval_id,
            "run_id": self.run_id,
            "tool_call_id": self.tool_call_id,
            "tool": self.tool,
            "args_preview": self.args_preview,
            "risk_level": self.risk_level,
            "diff_preview": self.diff_preview,
            "command_preview": self.command_preview,
            "reason": self.reason,
            "created_at": self.created_at,
            "timeout_seconds": self.timeout_seconds,
            "status": self.status,
            "resolved_at": self.resolved_at,
            "user_choice": self.user_choice,
            "edit_args_preview": self.edit_args_preview,
            "edit_applied": self.edit_applied,
            "edit_validation_result": self.edit_validation_result,
        }


class ApprovalTimeoutError(Exception):
    code = "ApprovalTimeout"
    user_message = "Approval request timed out. Moving run to NEEDS_HUMAN."
    recovery_hint = "Review the approval request manually or restart the run."


class ApprovalEditError(Exception):
    code = "ApprovalEditError"
    user_message = "Approval edit failed validation."
    recovery_hint = "Check the edited args and policy requirements."


def create_approval_request(
    run_id: str,
    tool_call_id: str,
    tool: str,
    args_preview: str,
    risk_level: str = "low",
    diff_preview: Optional[str] = None,
    command_preview: Optional[str] = None,
    reason: str = "",
    timeout_seconds: int = 1800,
) -> ApprovalRequest:
    return ApprovalRequest(
        run_id=run_id,
        tool_call_id=tool_call_id,
        tool=tool,
        args_preview=args_preview,
        risk_level=risk_level,
        diff_preview=diff_preview,
        command_preview=command_preview,
        reason=reason,
        timeout_seconds=timeout_seconds,
    )


def handle_approval_decision(
    request: ApprovalRequest,
    decision: str,
    edit_args: Optional[str] = None,
    consent_granted: bool = False,
) -> dict:
    """Process an approval decision (allow, reject, edit).

    If edit changes args, re-validate schema and policy.
    Returns result dict.
    """
    allowed_decisions = {"allow", "reject", "edit"}
    if decision not in allowed_decisions:
        decision = "reject"  # Default to reject for unknown decisions

    request.user_choice = decision
    request.status = decision
    request.resolved_at = datetime.utcnow().isoformat()

    result = {
        "approval_id": request.approval_id,
        "decision": decision,
        "status_before_resolution": "timeout" if request.is_expired() else "pending",
        "resolved_at": request.resolved_at,
        "approval_applied": False,
    }

    if decision == "allow":
        result["approval_applied"] = True
        result["message"] = "Approval granted. Proceeding with execution."
    elif decision == "reject":
        result["approval_applied"] = False
        result["message"] = "Approval rejected. Execution denied."
    elif decision == "edit":
        result["approval_applied"] = False
        result["message"] = "Approval edited. Re-validating args."
        if edit_args is not None:
            request.edit_args_preview = edit_args
            request.edit_applied = True
            # Re-validate schema and policy
            # For v1.7, we simulate validation: check edit_args contains no disallowed characters and doesn't exceed length
            validation_result = validate_edited_args(edit_args, request)
            request.edit_validation_result = validation_result
            result["edit_validation"] = validation_result
            if validation_result.get("valid", False):
                result["approval_applied"] = True
                result["message"] = "Edit validated; approval granted with edited args."
            else:
                result["approval_applied"] = False
                result["message"] = "Edit validation failed; approval denied."
        else:
            result["approval_applied"] = False
            result["message"] = "Edit selected but no edited args provided; approval denied."

    return result


def validate_edited_args(edit_args: str, request: ApprovalRequest) -> dict:
    """Re-validate edited args against schema and policy.

    For v1.7, minimal validation:
    - Args must not contain metacharacters (from firewall rules)
    - Args must not exceed max length
    - Policy engine must allow edited args (simulated by checking for hard deny patterns)
    """
    import re
    # Check for metacharacters (individual patterns to avoid regex set warnings)
    disallowed_patterns = [
        r";", r"\|", r"&&", r"\|\|", r"`", r"\$", r"\(", r"\)", r"<", r">", r"\*", r"\?",
    ]
    for pat in disallowed_patterns:
        if re.search(pat, edit_args):
            return {"valid": False, "reason": "Edited args contain disallowed metacharacters.", "policy_passed": False}
    # Length check
    if len(edit_args) > 10000:
        return {"valid": False, "reason": "Edited args exceed maximum length (10000 chars).", "policy_passed": False}
    # Policy check simulation: check if edit_args references any hard-denied tool names or patterns
    hard_denied_patterns = {"unknown_tool", "invalid_schema", "nonce_mismatch", "missing_policy_metadata"}
    lower_args = edit_args.lower()
    for denied in hard_denied_patterns:
        if denied in lower_args:
            return {"valid": False, "reason": f"Edited args contain hard-denied reference: {denied}.", "policy_passed": False}
    return {"valid": True, "reason": "Edited args passed validation.", "policy_passed": True}
