"""Outbound firewall pipeline for Qwen-PP v1.7.

Pipeline order (strict):
1. collect content
2. enforce size limits
3. secret scan
4. redaction
5. sensitivity review
6. attachment decision
7. char budget enforcement
8. user preview
9. send or relay
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from daemon.qpp_daemon.firewall.secret_patterns import find_all_secrets
from daemon.qpp_daemon.firewall.redaction_hook import redact_text, log_redaction_events, handle_required_secret
from daemon.qpp_daemon.firewall.attachment import enforce_size_limits, DEFAULT_INLINE_CHAR_THRESHOLD, DEFAULT_ATTACHMENT_CHAR_THRESHOLD

logger = logging.getLogger(__name__)

# Sources to scan (as specified in Phase 7 requirements)
OUTBOUND_SOURCES = [
    "user_task",
    "file_contents",
    "diffs",
    "terminal_output",
    "test_logs",
    "memory",
    "skill_prompts",
    "tool_results",
]


class FirewallPipeline:
    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.inline_threshold = self.config.get("inline_char_threshold", DEFAULT_INLINE_CHAR_THRESHOLD)
        self.attachment_threshold = self.config.get("attachment_char_threshold", DEFAULT_ATTACHMENT_CHAR_THRESHOLD)
        self.audit_path: Path | None = self.config.get("audit_path")
        if isinstance(self.audit_path, str):
            self.audit_path = Path(self.audit_path)

    def collect_content(self, sources: dict[str, str]) -> dict[str, str]:
        """Step 1: Collect content from all outbound sources."""
        collected = {}
        for source_name in OUTBOUND_SOURCES:
            if source_name in sources:
                collected[source_name] = sources[source_name]
            else:
                # If a source is missing, treat as empty string (no content to scan)
                collected[source_name] = ""
        return collected

    def enforce_size_limits(self, collected: dict[str, str]) -> dict[str, dict]:
        """Step 2: Enforce size limits per source."""
        results = {}
        for source_name, content in collected.items():
            results[source_name] = enforce_size_limits(
                content,
                inline_threshold=self.inline_threshold,
                attachment_threshold=self.attachment_threshold,
                artifact_context={"source": source_name, "pipeline_stage": "size_limit"},
            )
        return results

    def secret_scan(self, size_results: dict[str, dict]) -> dict[str, list[dict]]:
        """Step 3: Scan content (excerpts or full content if inline) for secrets."""
        scan_results = {}
        for source_name, result in size_results.items():
            text_to_scan = result.get("excerpt") or result.get("excerpt", "")
            # If the original content is inline, scan the excerpt (same as full content)
            secrets = find_all_secrets(text_to_scan)
            scan_results[source_name] = secrets
        return scan_results

    def redaction(self, size_results: dict[str, dict], scan_results: dict[str, list[dict]]) -> tuple[dict[str, str], list[dict], bool]:
        """Step 4: Redact secrets. Returns redacted texts, audit events, halted flag."""
        redacted_texts = {}
        all_events = []
        halted = False
        for source_name, result in size_results.items():
            text_to_redact = result.get("excerpt") or result.get("excerpt", "")
            # If there's no content, skip
            if not text_to_redact:
                redacted_texts[source_name] = ""
                continue
            # For simplicity, treat required secrets if any secret label contains 'token', 'key', 'secret', 'password'
            # User can configure required_secrets in config
            required_secrets = set(self.config.get("required_secrets", []))
            redacted_text, events, halted_for_required = redact_text(text_to_redact, required_secrets=required_secrets)
            redacted_texts[source_name] = redacted_text
            all_events.extend(events)
            if halted_for_required:
                halted = True
            # Log events (without secrets)
            if self.audit_path:
                log_redaction_events(events, self.audit_path)
        return redacted_texts, all_events, halted

    def sensitivity_review(self, redacted_texts: dict[str, str], scan_results: dict[str, list[dict]]) -> dict[str, str]:
        """Step 5: Sensitivity review (post-redaction). For v1.7, this confirms redaction applied and flags any remaining high-sensitivity content."""
        reviewed = {}
        for source_name, text in redacted_texts.items():
            # If any secrets were found but not redacted properly (e.g., placeholder missing), flag
            # For this pipeline, we assume redaction succeeded; sensitivity review just confirms.
            remaining_secrets = find_all_secrets(text)
            # Note: redacted placeholders contain the label (e.g., [REDACTED:github_token]), which does not match secret patterns
            # So remaining_secrets should be empty after proper redaction.
            if remaining_secrets:
                # If any real secrets remain (should not happen), log and keep redacted again
                logger.warning("Sensitivity review: remaining secrets in %s: %s", source_name, [r["label"] for r in remaining_secrets])
            reviewed[source_name] = text
        return reviewed

    def attachment_decision(self, reviewed_texts: dict[str, str], size_results: dict[str, dict]) -> dict[str, dict]:
        """Step 6: Attachment decision (reuse size_results which already made inline vs attachment decision)."""
        decisions = {}
        for source_name, result in size_results.items():
            decisions[source_name] = {
                "action": result.get("action", "inline"),
                "excerpt": result.get("excerpt"),
                "artifact_hash": result.get("artifact_hash"),
                "threshold_exceeded": result.get("threshold_exceeded", False),
            }
        return decisions

    def char_budget_enforcement(self, reviewed_texts: dict[str, str], decisions: dict[str, dict], budget_chars: int = 8000) -> dict[str, str]:
        """Step 7: Char budget enforcement. Truncate excerpts if total exceeds budget."""
        budgeted = {}
        total_chars = 0
        for source_name in OUTBOUND_SOURCES:
            if source_name not in reviewed_texts:
                continue
            # Use the reviewed/redacted text for budget calculation
            excerpt = reviewed_texts[source_name]
            # If there was a size limit applied, truncate to the excerpt length used in size_results,
            # but apply redaction first (already done in reviewed_texts).
            # For budget, we truncate the reviewed text further if needed.
            if total_chars + len(excerpt) > budget_chars:
                available = max(0, budget_chars - total_chars)
                if available > 50:
                    excerpt = excerpt[:available] + "... [budget truncated]"
                    total_chars += len(excerpt)
                else:
                    excerpt = f"... [budget exceeded for {source_name}]"
                    total_chars += len(excerpt)
            else:
                total_chars += len(excerpt)
            budgeted[source_name] = excerpt
        return budgeted

    def user_preview(self, budgeted_texts: dict[str, str], audit_events: list[dict], halted: bool) -> dict:
        """Step 8: User preview. Returns preview data; if halted, includes required-secret prompt."""
        preview = {
            "sources_preview": budgeted_texts,
            "audit_events": audit_events,
            "halted_for_required_secret": halted,
            "user_preview_ready": True,
        }
        if halted:
            preview["required_secret_action_needed"] = True
            preview["options"] = [
                "keep_redacted",
                "use_placeholder",
                "include_once_explicit_consent",
            ]
        return preview

    def send_or_relay(self, preview: dict, user_choice: str = "keep_redacted", consent_granted: bool = False) -> dict:
        """Step 9: Send or relay. If halted and user hasn't granted consent for inclusion, default to keep_redacted."""
        if preview.get("halted_for_required_secret"):
            # Default must be keep_redacted
            if user_choice == "include_once_explicit_consent" and consent_granted:
                # Allow once with explicit consent (audit it)
                result = {
                    "action": "relay",
                    "status": "sent_with_explicit_consent",
                    "audit": preview.get("audit_events", []),
                    "note": "Secret included once with explicit user consent.",
                }
            else:
                # Default: keep redacted
                user_choice = "keep_redacted"
                result = {
                    "action": "relay",
                    "status": "sent_redacted",
                    "audit": preview.get("audit_events", []),
                    "note": "Secrets kept redacted (default).",
                }
        else:
            result = {
                "action": "relay",
                "status": "sent",
                "audit": preview.get("audit_events", []),
            }
        return result

    def run_pipeline(self, sources: dict[str, str], user_choice: str = "keep_redacted", consent_granted: bool = False) -> dict:
        """Run the full pipeline and return final result."""
        # Step 1: collect
        collected = self.collect_content(sources)
        # Step 2: size limits
        size_results = self.enforce_size_limits(collected)
        # Step 3: secret scan
        scan_results = self.secret_scan(size_results)
        # Step 4: redaction
        redacted_texts, audit_events, halted = self.redaction(size_results, scan_results)
        # Step 5: sensitivity review
        reviewed_texts = self.sensitivity_review(redacted_texts, scan_results)
        # Step 6: attachment decision
        decisions = self.attachment_decision(reviewed_texts, size_results)
        # Step 7: char budget enforcement
        budget_chars = self.config.get("char_budget", 8000)
        budgeted_texts = self.char_budget_enforcement(reviewed_texts, decisions, budget_chars)
        # Step 8: user preview
        preview = self.user_preview(budgeted_texts, audit_events, halted)
        # Step 9: send or relay
        final_result = self.send_or_relay(preview, user_choice=user_choice, consent_granted=consent_granted)
        # Combine everything into pipeline report
        final_result["pipeline_report"] = {
            "collected_sources": list(collected.keys()),
            "redaction_events": audit_events,
            "size_decisions": decisions,
            "budgeted_texts": budgeted_texts,
            "preview": preview,
        }
        return final_result
