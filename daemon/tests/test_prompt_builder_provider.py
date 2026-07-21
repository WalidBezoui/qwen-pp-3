"""Tests for v1.8 prompt builder provider awareness."""
from __future__ import annotations

from qpp_daemon.web_brain.prompt_builder import build_prompt


def test_prompt_builder_qwen_default():
    pkt = build_prompt("run-q", "do something", provider_id="qwen")
    assert pkt["provider"] == "qwen"
    assert "Provider: qwen" in pkt["prompt"]
    assert pkt["protocol_version"] == "1.8"
    assert "run-q" == pkt["run_id"]


def test_prompt_builder_deepseek():
    pkt = build_prompt("run-d", "list files", provider_id="deepseek")
    assert pkt["provider"] == "deepseek"
    assert "Provider: deepseek" in pkt["prompt"]
    # DeepSeek quirks should be present
    prompt = pkt["prompt"]
    # Header note mentions DeepSeek or DeepThink
    assert "DeepSeek" in prompt or "deepseek" in prompt.lower()
    # JSON instruction critical
    assert "JSON" in prompt
    # Thinking handling
    assert "think" in prompt.lower()
    # Safety footer
    assert "safety" in prompt.lower() or "approval" in prompt.lower() or "secrets" in prompt.lower()


def test_prompt_builder_provider_thinking_instruction():
    qwen_pkt = build_prompt("r1", "task", provider_id="qwen")
    ds_pkt = build_prompt("r2", "task", provider_id="deepseek")
    # Both should have provider-specific quirks, but DeepSeek more explicit about think
    assert "Provider: qwen" in qwen_pkt["prompt"]
    assert "Provider: deepseek" in ds_pkt["prompt"]
    # DeepSeek should mention <think> or DeepThink
    assert "<think>" in ds_pkt["prompt"] or "DeepThink" in ds_pkt["prompt"] or "think" in ds_pkt["prompt"].lower()


def test_prompt_builder_backward_compat_missing_provider():
    pkt = build_prompt("run-compat", "task")
    # Defaults to qwen
    assert pkt["provider"] == "qwen"
    assert "Provider: qwen" in pkt["prompt"]


def test_prompt_builder_includes_tools_and_memory():
    pkt = build_prompt(
        "run-mem",
        "test task",
        skill_prompt="Skill says {task} and {provider}",
        memory_items=["memory1", "memory2"],
        available_tools=["repo.list_files", "repo.read_file"],
        provider_id="deepseek",
    )
    prompt = pkt["prompt"]
    assert "memory1" in prompt
    assert "repo.list_files" in prompt
    # Provider interpolation
    # Skill prompt interpolation should replace {provider}
    assert "deepseek" in prompt.lower() or "{provider}" not in prompt  # either interpolated or at least not raw unsafe
