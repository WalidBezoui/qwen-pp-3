"""Daemon-side parser skeleton for Qwen web responses."""
from __future__ import annotations

import json
import re
from typing import Optional, Any

from daemon.qpp_daemon.config import load_config
from daemon.qpp_daemon.state_machine import State


class ParseError(Exception):
    code = "ParseError"
    user_message = "Failed to parse the brain response."
    recovery_hint = "Check response format; manual relay or retry may help."


class NonceError(Exception):
    code = "NonceError"
    user_message = "Nonce mismatch. Response may be from a different turn or replayed."
    recovery_hint = "Restart run or use manual relay with correct nonce."


class SchemaError(Exception):
    code = "SchemaError"
    user_message = "Tool call does not match expected schema."
    recovery_hint = "Verify tool parameters. If uncertain, request clarification."


PROTOCOL_VERSION = "1.7"


def generate_nonce() -> str:
    import secrets
    return secrets.token_urlsafe(16)


def build_preamble(run_id: str, nonce: str, task: str, protocol_version: str = PROTOCOL_VERSION) -> str:
    return (
        f"[Qwen-PP Protocol v{protocol_version}]\n"
        f"Run ID: {run_id}\n"
        f"Nonce: {nonce}\n"
        f"Task: {task}\n"
        f"---\n"
    )


class ParserStrategies:
    """Multiple parser strategies for tool-call extraction."""

    @staticmethod
    def strict_nonce_tagged_json(text: str) -> Optional[dict[str, Any]]:
        # Look for a JSON block tagged with nonce
        pattern = r'\{"nonce"\s*:\s*"([^"]+)".*?\}'
        match = re.search(pattern, text, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(text[match.start():match.end()])
        except json.JSONDecodeError:
            return None

    @staticmethod
    def fenced_json_tool(text: str) -> Optional[dict[str, Any]]:
        # Look for ```json block with tool key
        match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                if "tool" in data:
                    return data
            except json.JSONDecodeError:
                pass
        # Try ```qpp
        match = re.search(r"```qpp\s*(.*?)\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        return None

    @staticmethod
    def json_repair(text: str) -> Optional[dict[str, Any]]:
        # Try to find any JSON object in text and repair
        # Find the first { and last }
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        snippet = text[start:end + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError:
            # Basic repair: fix missing quotes on keys
            repaired = re.sub(r"([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)(\s*:)", r"\1\"\2\"\3", snippet)
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                return None

    @classmethod
    def parse(cls, text: str, expected_nonce: Optional[str] = None) -> dict[str, Any]:
        # Try strict first
        result = cls.strict_nonce_tagged_json(text)
        if result is not None:
            if expected_nonce and result.get("nonce") != expected_nonce:
                raise NonceError(f"Expected nonce {expected_nonce}, got {result.get('nonce')}")
            return result
        # Try fenced
        result = cls.fenced_json_tool(text)
        if result is not None:
            if expected_nonce and result.get("nonce") != expected_nonce:
                raise NonceError(f"Expected nonce {expected_nonce}, got {result.get('nonce')}")
            return result
        # Try repair
        result = cls.json_repair(text)
        if result is not None:
            if expected_nonce and result.get("nonce") != expected_nonce:
                raise NonceError(f"Expected nonce {expected_nonce}, got {result.get('nonce')}")
            return result
        raise ParseError("No valid tool call found in response.")


def validate_schema(data: dict[str, Any], required_keys: list[str] = None) -> bool:
    required_keys = required_keys or ["tool", "parameters"]
    for k in required_keys:
        if k not in data:
            raise SchemaError(f"Missing required key: {k}")
    return True
