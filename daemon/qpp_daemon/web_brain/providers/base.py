"""Base BrainProvider dataclass for QPP v1.8 multi-brain support."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict


@dataclass
class SelectorSet:
    textarea: List[str] = field(default_factory=list)
    send_button: List[str] = field(default_factory=list)
    stop_button: List[str] = field(default_factory=list)
    response_container: List[str] = field(default_factory=list)
    copy_button: List[str] = field(default_factory=list)
    login_wall: List[str] = field(default_factory=list)
    challenge_banner: List[str] = field(default_factory=list)
    rate_limit_banner: List[str] = field(default_factory=list)


@dataclass
class PromptQuirks:
    header_note: str = ""
    json_instruction: str = ""
    thinking_wrapper_handling: str = ""
    ack_instruction: str = ""
    footer_safety: str = ""


@dataclass
class HealthPhrases:
    rate_limit: List[str] = field(default_factory=list)
    login: List[str] = field(default_factory=list)
    challenge: List[str] = field(default_factory=list)
    server_busy: List[str] = field(default_factory=list)


class BrainProvider:
    id: str = "unknown"
    display_name: str = "Unknown"
    origins: List[str] = []
    match_patterns: List[str] = []
    tos_url: str = ""
    tos_verification_required: bool = True
    selectors: SelectorSet = SelectorSet()
    prompt_quirks: PromptQuirks = PromptQuirks()
    health_phrases: HealthPhrases = HealthPhrases()
    auto_send_defaults: Dict[str, float] = {}

    def __init__(self):
        # Ensure mutable defaults are instance-specific
        self.origins = list(self.origins)
        self.match_patterns = list(self.match_patterns)
        self.auto_send_defaults = dict(self.auto_send_defaults)

    def build_preamble(self, run_id: str, nonce: str, task: str, protocol_version: str = "1.8") -> str:
        # Provider field is additive-only in v1.8, default qwen if missing for backward compat
        return (
            f"[QPP Protocol v{protocol_version}]\n"
            f"Run ID: {run_id}\n"
            f"Nonce: {nonce}\n"
            f"Provider: {self.id}\n"
            f"Task: {task}\n"
            f"---\n"
        )

    def clean_response_text(self, raw: str) -> str:
        # Default: no-op, subclasses override for tag stripping etc
        return raw

    def get_json_instruction(self) -> str:
        return self.prompt_quirks.json_instruction or (
            "CRITICAL: Output ONE valid JSON object with keys 'tool', 'parameters', 'nonce'. "
            "No prose, no markdown outside JSON. If you reason, finish then output JSON alone."
        )

    def get_thinking_instruction(self) -> str:
        return self.prompt_quirks.thinking_wrapper_handling or ""

    def get_safety_footer(self) -> str:
        return self.prompt_quirks.footer_safety or "Only use listed tools. Request approval for dangerous actions. Never store secrets."
