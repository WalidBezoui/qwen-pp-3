"""Extended secret pattern detection for outbound firewall (v1.7)."""
from __future__ import annotations

import re

# Each pattern returns a (label, regex_string) tuple.
# The label is used for [REDACTED:{label}] placeholders.
SECRET_PATTERNS = [
    # AWS Access Key ID
    ("aws_access_key", r"AKIA[0-9A-Z]{16}"),
    # AWS Secret Access Key (high-entropy 40-char base64-like)
    ("aws_secret", r"(?<![A-Za-z0-9/+=])[A-Za-z0-9/+=]{40}(?![A-Za-z0-9/+=])"),
    # GitHub token (classic or fine-grained)
    ("github_token", r"gh[pousr]_[A-Za-z0-9_]{36}|github_pat_[A-Za-z0-9_]{22,}"),
    # GitLab token
    ("gitlab_token", r"glpat-[A-Za-z0-9_\-]{20,}"),
    # Slack token
    ("slack_token", r"xox[baprs]-[0-9]{10,13}-[0-9]{10,13}(?:-[a-zA-Z0-9]{24})?"),
    # Google API Key
    ("google_api_key", r"AIza[0-9A-Za-z_\-]{35}"),
    # Private key block
    ("private_key", r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    # JWT (3 base64url segments separated by dots, typically >30 chars each segment)
    ("jwt", r"eyJ[A-Za-z0-9_-]*\.eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]*"),
    # Database connection strings (postgresql, mysql, sqlite, mongodb common prefixes with user/pass or host)
    ("db_connection_string", r"(?:postgresql|postgres|mysql|sqlite|mongodb|mssql)://[^:]+:[^@]+@[^/]+/[^\"]+"),
    # Password assignments in source/code/config
    ("password_assignment", r"(?i)(?:password|passwd|pwd)\s*=?\s*['\"]?[A-Za-z0-9_!@#$%^&*()\-+=]{6,}['\"]?"),
    # .env value assignments
    ("env_value", r"(?i)[A-Z_]+(?:_KEY|_SECRET|_TOKEN|_PASSWORD)\s*=?\s*['\"]?[A-Za-z0-9_!@#$%^&*()\-+=]{8,}['\"]?"),
    # High-entropy strings (16+ chars of alphanumeric/symbol with entropy-like mix)
    ("high_entropy", r"(?i)(?:[A-Za-z0-9+/]{32,}|[A-Fa-f0-9]{32,}|[A-Za-z0-9]{20,}[A-Z]{4,}[a-z]{4,}[0-9]{4,})"),
]


def get_patterns() -> list[tuple[str, re.Pattern]]:
    compiled = []
    for label, raw in SECRET_PATTERNS:
        try:
            compiled.append((label, re.compile(raw)))
        except re.error:
            # Skip malformed patterns
            continue
    return compiled


def find_all_secrets(text: str) -> list[dict]:
    """Find all secret matches and return structured results.
    Each result: {label, match_text, start, end}
    Does NOT include the actual secret value in logs; only label and position.
    """
    results = []
    compiled = get_patterns()
    for label, pattern in compiled:
        for match in pattern.finditer(text):
            # Never store the matched secret text in results
            results.append({
                "label": label,
                "start": match.start(),
                "end": match.end(),
            })
    # Sort by start index
    results.sort(key=lambda r: r["start"])
    return results
