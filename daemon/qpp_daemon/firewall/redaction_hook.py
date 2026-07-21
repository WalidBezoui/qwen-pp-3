"""Redaction logic for outbound firewall pipeline (v1.7).

Rules:
- Replace secrets with [REDACTED:{label}]
- Do not silently remove secrets (always replace with visible placeholder)
- Log redaction events without storing the secret value
- If a redacted secret appears required: halt and ask user whether to keep redacted, use placeholder, or include once with explicit consent
- Default: keep redacted
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from daemon.qpp_daemon.firewall.secret_patterns import find_all_secrets

logger = logging.getLogger(__name__)

REDACTION_PLACEHOLDER_TEMPLATE = "[REDACTED:{label}]"


def build_placeholder(label: str) -> str:
    return REDACTION_PLACEHOLDER_TEMPLATE.format(label=label)


def redact_text(text: str, required_secrets: set[str] | None = None) -> tuple[str, list[dict], bool]:
    """Apply redaction to text.

    Returns:
        (redacted_text, redaction_events, halted_for_required)
    redaction_events: list of {label, position_start, position_end, event_type}
    halted_for_required: bool indicating whether a required secret was found and user must respond.
    """
    redacted_text = text
    events: list[dict] = []
    halted_for_required = False
    secrets = find_all_secrets(text)

    # Process from end to start so replacements don't shift indices
    for secret_info in reversed(secrets):
        label = secret_info["label"]
        start = secret_info["start"]
        end = secret_info["end"]

        # Build audit event (no secret value stored)
        event = {
            "label": label,
            "position_start": start,
            "position_end": end,
            "event_type": "redacted",
        }
        events.insert(0, event)

        # Log event without secret value
        logger.info(
            "Redaction event: label=%s position=%d:%d event_type=%s",
            label, start, end, "redacted",
        )

        # Check if this secret type is considered required
        if required_secrets and label in required_secrets:
            halted_for_required = True
            event["event_type"] = "required_secret_found"
            event["halted"] = True
            # Replace with visible placeholder (default: keep redacted)
            placeholder = build_placeholder(label)
            redacted_text = redacted_text[:start] + placeholder + redacted_text[end:]
            # Adjust indices for earlier matches (already handled by processing reversed)
            # Log without value
            logger.info(
                "Required secret detected (halted): label=%s position=%d:%d",
                label, start, end,
            )
        else:
            # Default: keep redacted (always replace)
            placeholder = build_placeholder(label)
            redacted_text = redacted_text[:start] + placeholder + redacted_text[end:]

    events.sort(key=lambda e: e["position_start"])
    return redacted_text, events, halted_for_required


def log_redaction_events(events: list[dict], log_path: Path | None = None) -> None:
    """Write redaction audit log without secrets."""
    for event in events:
        # Ensure no secret value is present
        safe_event = {
            k: v for k, v in event.items() if k not in ("match_text", "secret_value", "raw_secret")
        }
        logger.info("Redaction audit: %s", safe_event)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            for event in events:
                safe_event = {
                    k: v for k, v in event.items() if k not in ("match_text", "secret_value", "raw_secret")
                }
                f.write(str(safe_event) + "\n")


def handle_required_secret(
    label: str,
    user_choice: str = "keep_redacted",
) -> str:
    """Handle a required secret scenario.

    user_choice options:
    - 'keep_redacted' (default): retain [REDACTED:{label}]
    - 'use_placeholder': same as keep_redacted (explicit confirmation)
    - 'include_once_explicit_consent': allow the original secret through once (requires explicit consent flag)

    If user_choice is not one of the above, default to keep_redacted.
    """
    allowed_choices = {"keep_redacted", "use_placeholder", "include_once_explicit_consent"}
    if user_choice not in allowed_choices:
        user_choice = "keep_redacted"
    if user_choice == "include_once_explicit_consent":
        # In a full interactive system, this would return the original secret with an audit flag.
        # For this pipeline, we document the consent and return the placeholder but flag it.
        return build_placeholder(f"{label}_with_explicit_consent")
    return build_placeholder(label)
