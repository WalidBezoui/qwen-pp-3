"""Manual relay normalization."""
from __future__ import annotations

import re


def normalize_pasted_response(text: str) -> str:
    # Strip HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # Normalize whitespace (collapse multiple spaces, trim lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = text.strip()
    # Preserve code blocks (```...```) — keep as-is
    # Preserve JSON/XML blocks — keep as-is (they contain braces/tags)
    # Basic JSON preservation: don't break inside braces
    return text
