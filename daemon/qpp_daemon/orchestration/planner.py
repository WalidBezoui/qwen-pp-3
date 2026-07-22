"""Task planner and step models for QPP v1.9 multi-step agentic orchestrator."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Optional


@dataclass
class PlanStep:
    step_id: int
    title: str
    description: str
    tool_hint: Optional[str] = None
    status: str = "pending"  # pending, executing, retrying, completed, failed, skipped
    retry_count: int = 0
    max_retries: int = 3
    result: Optional[Any] = None
    error: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TaskPlan:
    plan_id: str
    task: str
    provider_id: str
    steps: list[PlanStep] = field(default_factory=list)
    current_step_index: int = 0
    status: str = "planning"  # planning, in_progress, paused, completed, failed

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "task": self.task,
            "provider_id": self.provider_id,
            "steps": [s.to_dict() for s in self.steps],
            "current_step_index": self.current_step_index,
            "status": self.status,
        }

    def get_current_step(self) -> Optional[PlanStep]:
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None


def generate_initial_plan(task: str, provider_id: str = "qwen") -> TaskPlan:
    """Decompose user task into a structured multi-step plan."""
    plan_id = f"plan-{uuid.uuid4().hex[:8]}"
    lower_task = (task or "").lower()

    steps: list[PlanStep] = []

    # Heuristic decomposition based on task intent
    if any(k in lower_task for k in ["analyze", "explore", "structure", "overview", "inspect"]):
        steps.append(PlanStep(
            step_id=1,
            title="Inspect Workspace Structure",
            description="List repository files to understand project layout",
            tool_hint="repo.list_files",
        ))
        steps.append(PlanStep(
            step_id=2,
            title="Examine Key Source Files",
            description="Read core entry points and architecture files",
            tool_hint="repo.read_file",
        ))
        steps.append(PlanStep(
            step_id=3,
            title="Synthesize Analysis & Summary",
            description="Format structured architectural insights and recommendations",
            tool_hint=None,
        ))

    elif any(k in lower_task for k in ["build", "create", "refactor", "implement", "add", "fix", "patch"]):
        steps.append(PlanStep(
            step_id=1,
            title="Locate Target Code",
            description="Search files and check current implementation context",
            tool_hint="repo.search_text",
        ))
        steps.append(PlanStep(
            step_id=2,
            title="Inspect Implementation",
            description="Read target file contents to plan exact changes",
            tool_hint="repo.read_file",
        ))
        steps.append(PlanStep(
            step_id=3,
            title="Apply Code Changes",
            description="Apply unified diff or patch to target files",
            tool_hint="repo.apply_patch",
        ))
        steps.append(PlanStep(
            step_id=4,
            title="Run Verification Checks",
            description="Execute tests and typechecks to confirm fix",
            tool_hint="tests.run",
        ))

    elif any(k in lower_task for k in ["test", "pytest", "check", "verify", "lint"]):
        steps.append(PlanStep(
            step_id=1,
            title="Check Git Working Status",
            description="Verify unstaged changes before test run",
            tool_hint="git.status",
        ))
        steps.append(PlanStep(
            step_id=2,
            title="Execute Verification Suite",
            description="Run test runner / linter on repository",
            tool_hint="tests.run",
        ))
        steps.append(PlanStep(
            step_id=3,
            title="Report Test Results",
            description="Summarize test outcomes and failures if any",
            tool_hint=None,
        ))

    else:
        # Default single/dual step pipeline
        steps.append(PlanStep(
            step_id=1,
            title="Inspect & Process Task",
            description=f"Gather required context for: {task[:60]}...",
            tool_hint="repo.list_files",
        ))
        steps.append(PlanStep(
            step_id=2,
            title="Complete & Deliver Result",
            description="Synthesize final answer and output result",
            tool_hint=None,
        ))

    return TaskPlan(
        plan_id=plan_id,
        task=task,
        provider_id=provider_id,
        steps=steps,
        current_step_index=0,
        status="awaiting_approval",
    )


def generate_ai_plan(task: str, provider_id: str = "qwen", ai_raw_text: str = "") -> TaskPlan:
    """Generate a dynamic plan from AI response or fall back to heuristics."""
    from qpp_daemon.orchestration.machine import parse_ai_plan
    if ai_raw_text:
        parsed = parse_ai_plan(ai_raw_text)
        if parsed:
            parsed.task = task
            parsed.provider_id = provider_id
            parsed.status = "awaiting_approval"
            return parsed
    return generate_initial_plan(task, provider_id)
