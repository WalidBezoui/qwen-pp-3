"""Smart Orchestration Pipeline Machine — QPP v2.0 Agentic

This module replaces the static heuristic planner with a dynamic,
AI-driven orchestration engine. It asks the brain to generate steps,
visualizes them, waits for user Proceed, then advances step-by-step
with full context, beautiful framing, and adaptive AI response formatting.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Optional, Dict, List

from qpp_daemon.orchestration.planner import TaskPlan, PlanStep
from qpp_daemon.orchestration.executor import PlanExecutor


# ------------------------------------------------------------------
# AI Response Format Adapter (how the AI should respond)
# ------------------------------------------------------------------
AI_RESPONSE_SPEC = {
    "version": "2.0",
    "description": "Adaptive multi-phase response protocol for smart orchestration",
    "phases": {
        "planning": {
            "trigger": "User submits a task; pipeline asks brain to generate steps.",
            "required_format": "JSON object with 'steps' array.",
            "fields": {
                "steps": [
                    {
                        "step_id": "int",
                        "title": "string (max 60 chars)",
                        "description": "string (clear, actionable)",
                        "tool_hint": "string | null (e.g. 'repo.read_file', 'tests.run')",
                        "expected_output": "string (what success looks like)",
                    }
                ],
                "reasoning": "string (why this decomposition makes sense)",
                "risk_notes": "string | null (potential pitfalls or approvals needed)",
            },
            "visual_notes": "Show steps as numbered cards with icons. Highlight the first unexecuted step.",
        },
        "execution": {
            "trigger": "User clicks Proceed; pipeline feeds plan context + results.",
            "required_format": "ONE valid JSON object inside markdown fence.",
            "fields": {
                "tool": "string (must exist in available catalog)",
                "parameters": "object (validated against tool schema)",
                "reasoning": "string (why this tool, what it achieves for the active step)",
                "step_target": "int | null (which step in plan this serves)",
            },
            "visual_notes": "Show parsed tool call with syntax highlighting. Show result in a card with status color.",
        },
        "final_answer": {
            "trigger": "Plan complete or user requests summary.",
            "required_format": "JSON object with structured answer.",
            "fields": {
                "summary": "string (2-4 sentences, human-readable)",
                "results": "array of strings or objects (key findings / artifacts)",
                "next_steps": "string | null (if further action needed)",
                "visual_notes": "Render as a clean result card with green check, summary, and expandable details.",
            },
        },
    },
    "global_rules": [
        "Always wrap JSON output inside ```json ... ``` fences.",
        "Place reasoning BEFORE the JSON fence for execution phase.",
        "Place reasoning AFTER the JSON for planning phase (optional).",
        "Never ask passive filler questions. Be decisive.",
        "If uncertain about a step, suggest a verification sub-step rather than guessing.",
        "Reference the active step number when responding.",
    ],
}


def get_ai_response_spec() -> dict:
    return AI_RESPONSE_SPEC


# ------------------------------------------------------------------
# Dynamic AI Plan Generator
# ------------------------------------------------------------------
DYNAMIC_PLAN_PROMPT_TEMPLATE = """You are the Task Orchestration Planner for QPP v2.0.
The user has submitted the following task:

TASK: {task}

Your mission:
1. Analyze the task intent (analysis, build, fix, test, explore, refactor).
2. Decompose it into 2-5 clear, executable steps.
3. Each step must be actionable with one of the available tools or with direct reasoning.
4. Return ONLY a JSON object matching this schema:

{{
  "steps": [
    {{
      "step_id": 1,
      "title": "Short descriptive title",
      "description": "What exactly to do",
      "tool_hint": "repo.read_file | tests.run | repo.apply_patch | null",
      "expected_output": "What success looks like"
    }}
  ],
  "reasoning": "Brief explanation of the decomposition",
  "risk_notes": "Any approvals needed or risks"
}}

Available tool hints (use the closest match):
{available_tools_text}

Be concise. No prose outside the JSON fence unless explaining reasoning.
"""


def build_dynamic_plan_prompt(task: str, available_tools: List[str] = None) -> str:
    tools = available_tools or [
        "repo.list_files", "repo.read_file", "repo.search_text",
        "repo.apply_patch", "tests.run", "lint.run", "build.run",
        "git.status", "memory.search",
    ]
    tools_text = "\n".join(f"- {t}" for t in tools)
    return DYNAMIC_PLAN_PROMPT_TEMPLATE.format(
        task=task,
        available_tools_text=tools_text,
    )


def parse_ai_plan(raw_text: str) -> Optional[TaskPlan]:
    """Parse an AI-generated JSON plan from raw response text."""
    try:
        # Find JSON block
        start = raw_text.find("{")
        end = raw_text.rfind("}") + 1
        if start == -1 or end == 0:
            # Try array
            start = raw_text.find("[")
            end = raw_text.rfind("]") + 1
        if start == -1 or end == 0:
            return None
        data = json.loads(raw_text[start:end])
        if not isinstance(data, dict) or "steps" not in data:
            return None
        steps_data = data["steps"]
        steps: List[PlanStep] = []
        for i, s in enumerate(steps_data, start=1):
            steps.append(PlanStep(
                step_id=s.get("step_id", i),
                title=s.get("title", f"Step {i}"),
                description=s.get("description", ""),
                tool_hint=s.get("tool_hint"),
                status="pending",
            ))
        return TaskPlan(
            plan_id=f"plan-ai-{uuid.uuid4().hex[:8]}",
            task=data.get("task", "AI-generated plan"),
            provider_id=data.get("provider_id", "qwen"),
            steps=steps,
            status="awaiting_approval",
        )
    except Exception:
        return None


# ------------------------------------------------------------------
# Pipeline State Machine (high-level pipeline states)
# ------------------------------------------------------------------
PIPELINE_STATES = [
    "DISARMED",
    "PLANNING",           # Asking AI for steps
    "AWAITING_PLAN_APPROVAL",
    "APPROVED",           # User clicked Proceed
    "EXECUTING",          # Active step in progress
    "STEP_COMPLETE",      # Step done, showing results
    "COMPLETED",
    "FAILED",
    "PAUSED",
]


@dataclass
class PipelineState:
    current_state: str = "DISARMED"
    run_id: Optional[str] = None
    plan: Optional[TaskPlan] = None
    current_display_result: Optional[str] = None
    ai_reasoning: Optional[str] = None
    step_messages: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "current_state": self.current_state,
            "run_id": self.run_id,
            "plan": self.plan.to_dict() if self.plan else None,
            "current_display_result": self.current_display_result,
            "ai_reasoning": self.ai_reasoning,
            "step_messages": self.step_messages,
        }


# ------------------------------------------------------------------
# Smart Pipeline Controller
# ------------------------------------------------------------------
class SmartPipelineMachine:
    """Controls the full smart orchestration lifecycle."""

    def __init__(self):
        self.state = PipelineState()
        self.executor: Optional[PlanExecutor] = None

    def start_planning(self, task: str, provider_id: str = "qwen", available_tools: List[str] = None) -> dict:
        """Initiate dynamic AI-driven planning."""
        self.state.current_state = "PLANNING"
        self.state.run_id = f"run-{uuid.uuid4().hex[:8]}"
        # Generate initial heuristic plan (fallback) and AI prompt
        from qpp_daemon.orchestration.planner import generate_initial_plan
        heuristic_plan = generate_initial_plan(task, provider_id)
        # Store the AI prompt that would be sent to generate steps
        ai_prompt = build_dynamic_plan_prompt(task, available_tools)
        self.state.plan = heuristic_plan  # Will be overridden by AI response
        self.state.current_display_result = ai_prompt
        self.state.ai_reasoning = "Generating dynamic plan based on task analysis."
        return {
            "run_id": self.state.run_id,
            "state": self.state.current_state,
            "plan": self.state.plan.to_dict() if self.state.plan else None,
            "ai_prompt_preview": ai_prompt[:800] + ("..." if len(ai_prompt) > 800 else ""),
            "message": "Ask the AI to generate steps. Once shown, click Proceed to start.",
        }

    def receive_ai_plan(self, raw_ai_text: str, task: str = "", provider_id: str = "qwen") -> dict:
        """Process AI response and build the dynamic plan."""
        parsed = parse_ai_plan(raw_ai_text)
        if parsed is None:
            # Fallback: try to extract steps manually or fall back to heuristic
            from qpp_daemon.orchestration.planner import generate_initial_plan
            parsed = generate_initial_plan(task or "Extracted from AI", provider_id)
            self.state.current_display_result = "Failed to parse AI JSON plan. Falling back to heuristic decomposition."
        else:
            self.state.current_display_result = "AI-generated dynamic plan received successfully."
        self.state.plan = parsed
        self.state.current_state = "AWAITING_PLAN_APPROVAL"
        self.state.ai_reasoning = "Plan constructed from AI decomposition."
        return {
            "run_id": self.state.run_id,
            "state": self.state.current_state,
            "plan": self.state.plan.to_dict(),
            "message": "Review the AI-generated steps. Click Proceed to begin implementation.",
        }

    def proceed(self, external_executor: Optional[PlanExecutor] = None) -> dict:
        """User clicked Proceed — approve plan and start execution."""
        if not self.state.plan:
            return {"error": "No plan available. Start planning first."}
        self.state.current_state = "APPROVED"
        from qpp_daemon.orchestration.executor import PlanExecutor
        if external_executor is not None:
            self.executor = external_executor
        elif self.executor is None or self.executor.plan is not self.state.plan:
            self.executor = PlanExecutor(self.state.plan)
        # Only approve if not already in progress
        if self.executor.plan.status != "in_progress":
            self.executor.approve_and_start()
        else:
            # If already approved, ensure we are on the current step
            current_step = self.executor.get_current_step()
            if current_step is not None and current_step.status != "executing":
                current_step.status = "executing"
        self.state.current_state = "EXECUTING"
        return {
            "run_id": self.state.run_id,
            "state": self.state.current_state,
            "plan": self.state.plan.to_dict(),
            "current_step": self.state.plan.get_current_step().to_dict() if self.state.plan.get_current_step() else None,
            "message": "Implementation started. Executing step 1.",
        }

    def record_step_result(self, result: Any) -> dict:
        """Record a completed step and return updated state with beautiful framing."""
        if not self.executor:
            return {"error": "No active executor."}
        completed_step, is_done = self.executor.record_step_result(result)
        # Guard against None step
        if completed_step is None:
            completed_step = PlanStep(step_id=0, title="Unknown", description="No active step", status="completed", result=result)
        # Beautiful framing of the result
        result_str = str(result) if not isinstance(result, dict) else json.dumps(result, indent=2)
        result_summary = result_str[:600] + ("..." if len(result_str) > 600 else "")
        self.state.current_display_result = "## Step " + str(completed_step.step_id) + " Completed: " + completed_step.title + "\n\n**Result:**\n```\n" + result_summary + "\n```"
        if is_done:
            self.state.current_state = "COMPLETED"
            self.state.current_display_result += "\n\n✅ **Pipeline Complete.** All steps executed."
        else:
            self.state.current_state = "STEP_COMPLETE"
            next_step = self.executor.get_current_step()
            if next_step is not None:
                self.state.current_display_result += f"\n\n➡️ Next: Step {next_step.step_id} — {next_step.title}"
            else:
                self.state.current_display_result += "\n\n➡️ Pipeline finished."
            # Advance to next step execution
            self.executor.start_current_step()
            next_after = self.executor.get_current_step()
            if next_after is not None:
                self.state.current_state = "EXECUTING"
        return {
            "run_id": self.state.run_id,
            "state": self.state.current_state,
            "plan": self.state.plan.to_dict(),
            "display_result": self.state.current_display_result,
            "message": "Step completed. Showing results.",
        }

    def handle_step_failure(self, error_msg: str) -> dict:
        if not self.executor:
            return {"error": "No active executor."}
        step, should_retry = self.executor.handle_step_failure(error_msg)
        # Guard against None step
        if step is None:
            step = PlanStep(step_id=0, title="Unknown", description="No active step", status="failed", error=error_msg)
        self.state.current_display_result = f"## ⚠️ Step {step.step_id} Failed: {step.title}\n\n**Error:** `{error_msg}`\n**Retries:** {step.retry_count}/{step.max_retries}\n**Status:** {step.status}"
        if not should_retry:
            self.state.current_state = "FAILED"
        return {
            "run_id": self.state.run_id,
            "state": self.state.current_state,
            "plan": self.state.plan.to_dict(),
            "display_result": self.state.current_display_result,
            "message": f"Step failed ({step.status}). Retries used: {step.retry_count}.",
        }

    def build_context_string(self) -> str:
        if self.executor:
            return self.executor.build_step_context()
        if self.state.plan:
            completed = [s for s in self.state.plan.steps if s.status == "completed"]
            if completed:
                return "[ORCHESTRATION CONTEXT]\n" + "\n".join(
                    f"✓ Step {s.step_id}: {s.title} — {str(s.result)[:300]}" for s in completed
                )
        return ""

    def get_current_display(self) -> dict:
        return {
            "pipeline_state": self.state.to_dict(),
            "spec": AI_RESPONSE_SPEC,
            "context_string": self.build_context_string(),
        }