"""Attachment threshold logic for outbound firewall pipeline (v1.7)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from daemon.qpp_daemon.artifacts.store import store_artifact

# Default thresholds (configurable via Config or environment)
DEFAULT_INLINE_CHAR_THRESHOLD = 2000
DEFAULT_ATTACHMENT_CHAR_THRESHOLD = 10000


def enforce_size_limits(
    content: str,
    inline_threshold: int = DEFAULT_INLINE_CHAR_THRESHOLD,
    attachment_threshold: int = DEFAULT_ATTACHMENT_CHAR_THRESHOLD,
    artifact_context: dict | None = None,
) -> dict:
    """Enforce content size limits and decide inline vs attachment.

    Returns:
        {
            "action": "inline" | "attachment" | "attachment_only",
            "excerpt": str | None,
            "artifact_hash": str | None,
            "char_count": int,
            "threshold_exceeded": bool,
        }
    """
    char_count = len(content)
    result: dict = {
        "action": "inline",
        "excerpt": None,
        "artifact_hash": None,
        "char_count": char_count,
        "threshold_exceeded": False,
    }

    if char_count > attachment_threshold:
        # Exceeds attachment threshold: do not inline full content
        result["action"] = "attachment_only"
        result["threshold_exceeded"] = True
        result["excerpt"] = content[:200] + "... [content exceeds attachment threshold; see artifact]"
        # Store full content as artifact (always store for audit)
        artifact_hash = store_artifact(
            content.encode("utf-8", errors="replace"),
            artifact_context or {"type": "attachment_only", "reason": "exceeds_attachment_threshold"},
        )
        result["artifact_hash"] = artifact_hash
    elif char_count > inline_threshold:
        # Exceeds inline threshold but within attachment limit: store artifact and include excerpt
        result["action"] = "attachment"
        result["threshold_exceeded"] = True
        result["excerpt"] = content[:inline_threshold] + f"... [truncated; {char_count} chars; see artifact]"
        artifact_hash = store_artifact(
            content.encode("utf-8", errors="replace"),
            artifact_context or {"type": "attachment", "reason": "exceeds_inline_threshold"},
        )
        result["artifact_hash"] = artifact_hash
    else:
        # Within inline threshold: include full content
        result["excerpt"] = content

    return result
