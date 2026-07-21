"""Daemon-side parser skeleton for Qwen web responses."""
from __future__ import annotations

import json
import re
from typing import Optional, Any

from qpp_daemon.config import load_config
from qpp_daemon.state_machine import State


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


PROTOCOL_VERSION = "1.8"

RE_THINK_INNER = re.compile(r"<think>(?:(?!<think>)[\s\S])*?</think>", re.DOTALL | re.IGNORECASE)
RE_THOUGHT_INNER = re.compile(r"<thought>(?:(?!<thought>)[\s\S])*?</thought>", re.DOTALL | re.IGNORECASE)
RE_THINK_ALT_INNER = re.compile(r"◁think▷(?:(?!◁think▷)[\s\S])*?◁/think▷", re.DOTALL | re.IGNORECASE)
RE_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
RE_THOUGHT = re.compile(r"<thought>.*?</thought>", re.DOTALL | re.IGNORECASE)
RE_THINK_ALT = re.compile(r"◁think▷.*?◁/think▷", re.DOTALL | re.IGNORECASE)


def generate_nonce() -> str:
    import secrets
    return secrets.token_urlsafe(16)


def clean_thinking_tags(text: str) -> str:
    if not isinstance(text, str):
        return ""
    prev = None
    cur = text
    for _ in range(20):
        if prev == cur:
            break
        prev = cur
        cur = RE_THINK_INNER.sub("", cur)
        cur = RE_THOUGHT_INNER.sub("", cur)
        cur = RE_THINK_ALT_INNER.sub("", cur)
        cur = RE_THINK.sub("", cur)
        cur = RE_THOUGHT.sub("", cur)
        cur = RE_THINK_ALT.sub("", cur)
        if cur == prev:
            break
    return cur


def build_preamble(run_id: str, nonce: str, task: str, protocol_version: str = PROTOCOL_VERSION, provider: str = "qwen") -> str:
    prov = (provider or "qwen").strip().lower()
    return (
        f"[QPP Protocol v{protocol_version}]\n"
        f"Run ID: {run_id}\n"
        f"Nonce: {nonce}\n"
        f"Provider: {prov}\n"
        f"Task: {task}\n"
        f"---\n"
    )


class ParserStrategies:
    @staticmethod
    def clean_unicode_whitespace(text: str) -> str:
        if not isinstance(text, str):
            return ""
        return (
            text.replace("\xa0", " ")
            .replace("\u00a0", " ")
            .replace("\u200b", "")
            .replace("\u200c", "")
            .replace("\u200d", "")
            .replace("\ufeff", "")
        )

    @staticmethod
    def strip_ab_comparison(text: str) -> str:
        if not isinstance(text, str):
            return ""
        text = ParserStrategies.clean_unicode_whitespace(text)
        if "Response 1" in text and ("Response 2" in text or "I prefer this response" in text or "Which response do you prefer" in text):
            m = re.search(r'Response\s*1\s*(.*?)(?:I\s*prefer\s*this\s*response|Response\s*2|$)', text, re.DOTALL | re.IGNORECASE)
            if m:
                extracted = m.group(1).strip()
                extracted = re.sub(r'Thinking\s*(?:completed|process)(?:\s*>)?\s*', '', extracted, flags=re.IGNORECASE).strip()
                if extracted:
                    return extracted
        return text

    @staticmethod
    def clean_thinking_tags(text: str) -> str:
        return clean_thinking_tags(text)

    @staticmethod
    def strip_provider_wrapper(text: str) -> str:
        text = ParserStrategies.clean_unicode_whitespace(text)
        text = ParserStrategies.strip_ab_comparison(text)
        text = ParserStrategies.clean_thinking_tags(text)
        return text

    @staticmethod
    def clean_line_numbers(text: str) -> str:
        text = ParserStrategies.strip_ab_comparison(text)
        text = ParserStrategies.clean_thinking_tags(text)
        lines = text.splitlines()
        cleaned = []
        for line in lines:
            subbed = re.sub(r'^\s*\d+\s*(?=[{"}\\\]a-zA-Z_`0-9-]+)', '', line)
            subbed = re.sub(r'^\s*\d+\s*$', '', subbed)
            subbed = re.sub(r'^(?:json|javascript|python|bash|qpp)\s*$', '', subbed, flags=re.IGNORECASE)
            if subbed.strip():
                cleaned.append(subbed)
        joined = "\n".join(cleaned)
        joined = re.sub(r'^\s*\d+(?=\{)', '', joined)
        joined = re.sub(r'^\s*\d+(?=```)', '', joined)
        return joined.strip()

    @staticmethod
    def extract_balanced_json_objects(text: str) -> list[str]:
        objects = []
        start_idx = -1
        brace_count = 0
        in_string = False
        escape = False
        for i, char in enumerate(text):
            if char == '"' and not escape:
                in_string = not in_string
            elif char == '\\\\' and not escape:
                escape = True
                continue
            escape = False
            if not in_string:
                if char == '{':
                    if brace_count == 0:
                        start_idx = i
                    brace_count += 1
                elif char == '}':
                    if brace_count > 0:
                        brace_count -= 1
                        if brace_count == 0 and start_idx != -1:
                            objects.append(text[start_idx : i + 1])
                            start_idx = -1
        return objects

    @staticmethod
    def strict_nonce_tagged_json(text: str) -> Optional[dict[str, Any]]:
        clean_text = ParserStrategies.clean_line_numbers(text)
        for snippet in ParserStrategies.extract_balanced_json_objects(clean_text):
            snippet = ParserStrategies.clean_unicode_whitespace(snippet)
            try:
                data = json.loads(snippet)
                if isinstance(data, dict) and ("tool" in data or "nonce" in data):
                    return data
            except json.JSONDecodeError:
                continue
        return None

    @staticmethod
    def fenced_json_tool(text: str) -> Optional[dict[str, Any]]:
        clean_text = ParserStrategies.clean_line_numbers(text)
        for match in re.finditer(r"```(?:json|qpp)?\s*(.*?)\s*```", clean_text, re.DOTALL | re.IGNORECASE):
            snippet = match.group(1).strip()
            snippet_clean = ParserStrategies.clean_line_numbers(snippet)
            for obj_snippet in ParserStrategies.extract_balanced_json_objects(snippet_clean):
                obj_snippet = ParserStrategies.clean_unicode_whitespace(obj_snippet)
                try:
                    data = json.loads(obj_snippet)
                    if isinstance(data, dict) and ("tool" in data or "nonce" in data):
                        return data
                except json.JSONDecodeError:
                    continue
        return None

    @staticmethod
    def json_repair(text: str) -> Optional[dict[str, Any]]:
        clean_text = ParserStrategies.clean_line_numbers(text)
        for snippet in ParserStrategies.extract_balanced_json_objects(clean_text):
            snippet = ParserStrategies.clean_unicode_whitespace(snippet)
            try:
                data = json.loads(snippet)
                if isinstance(data, dict) and ("tool" in data or "nonce" in data):
                    return data
            except json.JSONDecodeError:
                repaired = re.sub(r"([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)(\s*:)", r'\1"\2"\3', snippet)
                repaired = re.sub(r",\s*}", "}", repaired)
                try:
                    data = json.loads(repaired)
                    if isinstance(data, dict) and ("tool" in data or "nonce" in data):
                        return data
                except json.JSONDecodeError:
                    pass
        return None

    @classmethod
    def parse(cls, text: str, expected_nonce: Optional[str] = None, provider_id: Optional[str] = None) -> dict[str, Any]:
        text = cls.strip_ab_comparison(text)
        text = cls.clean_thinking_tags(text)
        result = cls.strict_nonce_tagged_json(text)
        if result is not None:
            if expected_nonce and result.get("nonce") != expected_nonce:
                raise NonceError(f"Expected nonce {expected_nonce}, got {result.get('nonce')}")
            return result
        result = cls.fenced_json_tool(text)
        if result is not None:
            if expected_nonce and result.get("nonce") != expected_nonce:
                raise NonceError(f"Expected nonce {expected_nonce}, got {result.get('nonce')}")
            return result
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
