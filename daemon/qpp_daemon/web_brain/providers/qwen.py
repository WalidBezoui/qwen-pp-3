"""Qwen brain provider — preserves v1.7 behavior, now as a provider."""
from __future__ import annotations

from .base import BrainProvider, SelectorSet, PromptQuirks, HealthPhrases


class QwenProvider(BrainProvider):
    def __init__(self):
        self.id = "qwen"
        self.display_name = "Qwen"
        self.origins = ["https://chat.qwen.ai"]
        self.match_patterns = ["https://chat.qwen.ai/*"]
        self.tos_url = "https://chat.qwen.ai/tos"
        self.tos_verification_required = True
        self.selectors = SelectorSet(
            textarea=[
                "[data-testid='chat-input']",
                "[data-role='input']",
                "[aria-label='Type a message']",
                "[aria-label='Message input']",
                "textarea[placeholder*='message']",
                "textarea[placeholder*='prompt']",
                "[role='textbox']",
                "[contenteditable='true']",
                ".chat-input textarea",
                ".message-box textarea",
                "textarea",
            ],
            send_button=[
                "[aria-label*='Send' i]",
                "[data-testid*='send' i]",
                "button[type='submit']",
                ".send-button",
                ".send-btn",
                "button[class*='send' i]",
            ],
            stop_button=[
                "[aria-label='Stop generating']",
                ".stop-button",
            ],
            response_container=[
                "[data-message-author-role='assistant']",
                "[data-role='assistant']",
                "[class*='assistant-message']",
                ".message:last-child",
                ".response-container",
                ".markdown-body",
                ".prose",
            ],
            copy_button=[
                "[aria-label='Copy']",
                ".copy-button",
            ],
            login_wall=[
                ".login-wall",
                "[data-testid='login-wall']",
                ".challenge-banner",
            ],
            challenge_banner=[
                ".challenge-banner",
                "[data-testid='challenge']",
            ],
            rate_limit_banner=[
                ".ant-message-error",
                ".ant-alert-error",
                "[data-testid='toast-error']",
                ".system-error-banner",
            ],
        )
        self.prompt_quirks = PromptQuirks(
            header_note="You are Qwen, a helpful coding assistant. Local tools available via JSON.",
            json_instruction=(
                "Output ONLY one JSON object with 'tool','parameters','nonce'. "
                "No explanation outside JSON. Wrap in ```json fence if needed but JSON must be valid."
            ),
            thinking_wrapper_handling="If you use thinking tags, place final JSON AFTER closing tag.",
            ack_instruction='For multi-part transfers, respond exactly: "ACK PART x/y" and wait.',
            footer_safety="Only use listed tools. Request approval for dangerous actions. Never store secrets.",
        )
        self.health_phrases = HealthPhrases(
            rate_limit=["rate limit", "too many requests", "frequency exceeded"],
            login=["log in", "sign in", "login wall"],
            challenge=["challenge", "captcha", "verify you are human"],
            server_busy=[],
        )
        self.auto_send_defaults = {"min_delay": 5.0, "max_delay": 60.0}
