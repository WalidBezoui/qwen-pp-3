"""Skill invocation events for timeline tracking."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class SkillInvocationEvent:
    skill_name: str
    turn_id: int = 0
    tool_call_id: str = ""
    timestamp: float = field(default_factory=time.time)
    status: str = "invoked"
    allowed_tools: list[str] = field(default_factory=list)
