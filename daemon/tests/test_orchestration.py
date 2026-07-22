"""Unit tests for QPP v1.9 multi-step agentic orchestration and task planner."""
from __future__ import annotations

import pytest
from qpp_daemon.orchestration.planner import generate_initial_plan, TaskPlan, PlanStep
from qpp_daemon.orchestration.executor import PlanExecutor


def test_generate_initial_plan_analysis():
    plan = generate_initial_plan("Analyze repository structure and overview architecture", provider_id="deepseek")
    assert isinstance(plan, TaskPlan)
    assert plan.provider_id == "deepseek"
    assert len(plan.steps) >= 3
    assert plan.steps[0].tool_hint == "repo.list_files"


def test_generate_initial_plan_refactor():
    plan = generate_initial_plan("Refactor auth module and fix bugs", provider_id="qwen")
    assert isinstance(plan, TaskPlan)
    assert len(plan.steps) == 4
    assert plan.steps[2].tool_hint == "repo.apply_patch"


def test_executor_progression():
    plan = generate_initial_plan("Run tests and report results", provider_id="qwen")
    executor = PlanExecutor(plan)

    step1 = executor.get_current_step()
    assert step1 is not None
    assert step1.step_id == 1

    executor.start_current_step()
    assert step1.status == "executing"

    completed_step, is_done = executor.record_step_result({"status": "ok", "files": ["a.txt"]})
    assert completed_step.status == "completed"
    assert is_done is False
    assert executor.plan.current_step_index == 1

    context = executor.build_step_context()
    assert "✓ Step 1" in context
    assert "Active Step 2" in context


def test_executor_retry_logic():
    plan = generate_initial_plan("Test plan", provider_id="deepseek")
    executor = PlanExecutor(plan)

    step1 = executor.start_current_step()
    curr_step, should_retry = executor.handle_step_failure("Timeout error")
    assert should_retry is True
    assert curr_step.status == "retrying"
    assert curr_step.retry_count == 1
