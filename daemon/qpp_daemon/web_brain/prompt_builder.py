"""Daemon-side prompt builder for QPP v1.8 multi-brain."""
from __future__ import annotations

from qpp_daemon.config import load_config
from qpp_daemon.web_brain.parser import PROTOCOL_VERSION, generate_nonce, build_preamble
from qpp_daemon.web_brain.providers import get_provider
from qpp_daemon.skills.template_engine import interpolate_skill_prompt


def build_prompt(
    run_id: str,
    task: str,
    skill_prompt: str = "",
    memory_items: list[str] = None,
    available_tools: list[str] = None,
    provider_id: str = "qwen",
    plan_context: str = "",
) -> dict[str, str]:
    if not available_tools:
        from qpp_daemon.tools.registry import get_default_tools_catalog
        available_tools = get_default_tools_catalog()
    nonce = generate_nonce()
    provider = get_provider(provider_id or "qwen")
    preamble = build_preamble(run_id, nonce, task, PROTOCOL_VERSION, provider=provider.id)
    memory_text = "\n".join(memory_items or [])
    tools_text = "\n".join(f"- {t}" for t in available_tools)
    context = {
        "task": task,
        "project_context": task,
        "memory_context": "\n".join(memory_items or []),
        "tool_catalog": "\n".join(f"- {t}" for t in (available_tools or [])),
        "safety_rules": provider.get_safety_footer() if hasattr(provider, "get_safety_footer") else "Only use listed tools. Request approval for dangerous actions. Never store secrets.",
        "provider": provider.id,
    }
    interpolated_skill = interpolate_skill_prompt(skill_prompt, context)
    provider_note = provider.prompt_quirks.header_note if provider.prompt_quirks.header_note else ""
    json_instr = provider.get_json_instruction()
    thinking_handling = provider.get_thinking_instruction()
    ack_instr = provider.prompt_quirks.ack_instruction
    decisive_rules = (
        "DECISIVE AGENT EXECUTION RULES:\n"
        "- NEVER ask passive conversational filler questions (e.g. 'Would you like me to read file X next?' or 'To analyze further I need...').\n"
        "- BE DECISIVE: If information or file content is needed to complete the active step, invoke the appropriate tool (e.g., repo.read_file, repo.list_files, repo.search_text) IMMEDIATELY.\n"
        "- Format all explanations cleanly using GFM Markdown (headers, code blocks with language tags, tables, callouts) without trailing filler.\n"
    )

    footer_safety = provider.get_safety_footer() if hasattr(provider, "get_safety_footer") else provider.prompt_quirks.footer_safety or "Only use listed tools. Request approval for dangerous actions. Never store secrets."
    plan_section = f"[ORCHESTRATION PLAN CONTEXT]\n{plan_context}\n---\n" if plan_context else "[ORCHESTRATION PLAN CONTEXT]\nNo active multi-step plan. Proceed with direct execution or request plan generation.\n---\n"

    prompt_text = (
        f"{preamble}\n"
        f"{provider_note}\n"
        f"{json_instr}\n"
        f"{thinking_handling}\n"
        f"{ack_instr}\n"
        f"{decisive_rules}\n"
        f"{plan_section}"
        f"{interpolated_skill}\n"
        f"Memory:\n{memory_text}\n"
        f"Available tools:\n{tools_text}\n"
        f"Safety rules: {footer_safety}\n"
    )
    return {
        "run_id": run_id,
        "nonce": nonce,
        "prompt": prompt_text,
        "protocol_version": PROTOCOL_VERSION,
        "provider": provider.id,
    }
