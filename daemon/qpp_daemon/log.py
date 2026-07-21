"""Structured logging with correlation IDs and secret redaction."""
from __future__ import annotations

import logging
import re

import structlog


def configure_structlog(log_level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(
        format="%(message)s",
        stream=None,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )


REDACTION_PATTERN = re.compile(r"(?i)(password|secret|token|key|api_key|credential)[:=]\s*[^\s]+")
REDACTION_PLACEHOLDER = "[REDACTED:{label}]"


def redact_text(text: str) -> str:
    def _repl(match: re.Match) -> str:
        label = match.group(1) or "secret"
        return REDACTION_PLACEHOLDER.format(label=label.lower())
    return REDACTION_PATTERN.sub(_repl, text)
