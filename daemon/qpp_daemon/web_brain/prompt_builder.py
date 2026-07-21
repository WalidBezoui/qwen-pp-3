"""Daemon-side prompt builder skeleton."""
from __future__ import annotations

from daemon.qpp_daemon.config import load_config
from daemon.qpp_daemon.web_brain.parser import PROTOCOL_VERSION, generate_nonce, build_preamble
from daemon.qpp_daemon.skills.template_engine import interpolate_skill_prompt


def build_prompt(run_id: str, task: str, skill_prompt: str = "", memory_items: list[str] = None, available_tools: list[str] = None) -> dict[str, str]:
    nonce = generate_nonce()
    preamble = build_preamble(run_id, nonce, task, PROTOCOL_VERSION)
    memory_text = "\n".join(memory_items or [])
    tools_text = "\n".join(f"- {t}" for t in (available_tools or []))
    # Interpolate safe variables in skill prompt
    context = {
        "task": task,
        "project_context": task,  # Simplified; in production would load .qpp.yaml/project info
        "memory_context": "\n".join(memory_items or []),
        "tool_catalog": "\n".join(f"- {t}" for t in (available_tools or [])),
        "safety_rules": "Only use listed tools. Request approval for dangerous actions. Never store secrets.",
    }
    interpolated_skill = interpolate_skill_prompt(skill_prompt, context)
    prompt_text = (
        f"{preamble}\n"
        f"{interpolated_skill}\n"
        f"Memory:\n{memory_text}\n"
        f"Available tools:\n{tools_text}\n"
        f"Safety rules: Only use listed tools. Request approval for dangerous actions. Never store secrets.\n"
    )
    return {
        "run_id": run_id,
        "nonce": nonce,
        "prompt": prompt_text,
        "protocol_version": PROTOCOL_VERSION,
    }
