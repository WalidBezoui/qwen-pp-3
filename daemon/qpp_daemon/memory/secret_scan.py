"""Basic secret scanning for memory storage/retrieval."""
from __future__ import annotations

SECRET_PATTERNS = [
    r"api[_-]?key[s]?[=:\s]*([a-zA-Z0-9_\-]{16,64})",
    r"secret[_-]?key[s]?[=:\s]*([a-zA-Z0-9_\-]{16,64})",
    r"password[s]?[=:\s]*([a-zA-Z0-9_\-]{8,})",
    r"token[s]?[=:\s]*([a-zA-Z0-9_\-]{16,64})",
]


def contains_secrets(text: str) -> bool:
    import re
    for pat in SECRET_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            return True
    return False
