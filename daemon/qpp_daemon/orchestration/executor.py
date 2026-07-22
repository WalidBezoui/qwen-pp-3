"""Plan executor managing step progression, context feeding, and retries."""
from __future__ import annotations

import logging
from typing import Any, Optional, Tuple

from qpp_daemon.orchestration.planner import TaskPlan, PlanStep

logger = logging.getLogger(__name__)


class PlanExecutor:
    def __init__(self, plan: TaskPlan):
        self.plan = plan

    def get_current_step(self) -> Optional[PlanStep]:
        return self.plan.get_current_step()

    def approve_and_start(self) -> Optional[PlanStep]:
        self.plan.status = "in_progress"
        return self.start_current_step()

    def start_current_step(self) -> Optional[PlanStep]:
        step = self.get_current_step()
        if step:
            step.status = "executing"
            logger.info("Plan %s: Started step %d (%s)", self.plan.plan_id, step.step_id, step.title)
        return step

    def record_step_result(self, result: Any) -> Tuple[Optional[PlanStep], bool]:
        """Record success of current step and advance to next step.
        Returns (completed_step, is_plan_complete).
        """
        step = self.get_current_step()
        if not step:
            return None, True

        step.status = "completed"
        step.result = result
        step.error = None
        logger.info("Plan %s: Completed step %d (%s)", self.plan.plan_id, step.step_id, step.title)

        # Advance step index
        self.plan.current_step_index += 1
        if self.plan.current_step_index >= len(self.plan.steps):
            self.plan.status = "completed"
            return step, True

        # Start next step
        next_step = self.get_current_step()
        if next_step:
            next_step.status = "executing"
        return step, False

    def handle_step_failure(self, error_msg: str) -> Tuple[Optional[PlanStep], bool]:
        """Handle failure of current step with retry logic.
        Returns (current_step, should_retry).
        """
        step = self.get_current_step()
        if not step:
            return None, False

        step.error = error_msg
        if step.retry_count < step.max_retries:
            step.retry_count += 1
            step.status = "retrying"
            logger.warning("Plan %s: Retrying step %d (%d/%d): %s", self.plan.plan_id, step.step_id, step.retry_count, step.max_retries, error_msg)
            return step, True
        else:
            step.status = "failed"
            self.plan.status = "failed"
            logger.error("Plan %s: Step %d failed max retries: %s", self.plan.plan_id, step.step_id, error_msg)
            return step, False

    def build_step_context(self) -> str:
        """Build context string feeding previous completed step results to next step."""
        completed_steps = [s for s in self.plan.steps if s.status == "completed"]
        if not completed_steps:
            return ""

        context_parts = ["[ORCHESTRATION PIPELINE PROGRESS]"]
        for s in completed_steps:
            res_summary = str(s.result)[:500] if s.result else "Success"
            context_parts.append(f"✓ Step {s.step_id} ({s.title}): {res_summary}")

        curr = self.get_current_step()
        if curr:
            context_parts.append(f"➜ Active Step {curr.step_id}/{len(self.plan.steps)}: {curr.title} - {curr.description}")

        return "\n".join(context_parts)
