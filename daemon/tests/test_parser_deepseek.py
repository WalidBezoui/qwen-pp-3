"""Tests for v1.8 parser DeepSeek compatibility — think-tag stripping."""
from __future__ import annotations

import json
from qpp_daemon.web_brain.parser import ParserStrategies, clean_thinking_tags, PROTOCOL_VERSION, build_preamble


def test_clean_thinking_tags_basic():
    raw = "<think>reasoning</think> rest"
    cleaned = clean_thinking_tags(raw)
    assert "reasoning" not in cleaned
    assert "rest" in cleaned


def test_clean_thinking_tags_multiple():
    raw = "<think>first</think> middle <think>second</thought> end"
    # second has mismatched tag? Our regex handles <think> only, but also <thought>
    cleaned = clean_thinking_tags("<think>first</think> middle <thought>second</thought> end")
    assert "first" not in cleaned
    assert "second" not in cleaned
    assert "middle" in cleaned


def test_clean_thinking_tags_nested_iterative():
    raw = "<think>outer <think>inner</think> outer2</think> final {\"tool\":\"x\"}"
    cleaned = clean_thinking_tags(raw)
    assert "outer" not in cleaned
    assert "inner" not in cleaned
    assert "final" in cleaned


def test_parser_deepseek_mixed_reasoning_json():
    # DeepSeek R1 emits thinking then JSON
    text = """<think>
The user wants to list files. I should use repo.list_files with directory ".".
No secrets needed.
</think>

```json
{"tool":"repo.list_files","parameters":{"directory":"."},"nonce":"abc123"}
```"""
    result = ParserStrategies.parse(text)
    assert result["tool"] == "repo.list_files"
    assert result["parameters"]["directory"] == "."
    assert result["nonce"] == "abc123"


def test_parser_deepseek_json_outside_think():
    text = "<think>some long reasoning about tool usage</think>\n\n{\"tool\":\"repo.read_file\",\"parameters\":{\"path\":\"README.md\"},\"nonce\":\"n1\"}"
    result = ParserStrategies.parse(text)
    assert result["tool"] == "repo.read_file"
    assert result["parameters"]["path"] == "README.md"


def test_parser_deepseek_final_answer_with_think_stripped():
    # When it's final answer, thinking should be stripped for display but parse should fail → final_answer path
    # Here we test clean_thinking_tags used for final answer cleaning
    raw = "<think>I need to summarize</think>\n\nFinal answer is 42."
    cleaned = clean_thinking_tags(raw)
    assert "summarize" not in cleaned
    assert "Final answer is 42." in cleaned
    # Parser should raise ParseError for no tool
    from qpp_daemon.web_brain.parser import ParseError
    try:
        ParserStrategies.parse(raw)
        # If it parses, it must not have tool? Actually raw has no tool json, so should raise
        assert False, "Should have raised ParseError"
    except ParseError:
        pass


def test_parser_qwen_still_works():
    # Ensure Qwen flow unchanged
    text = '{"tool":"repo.list_files","parameters":{"directory":"."},"nonce":"q123"}'
    result = ParserStrategies.parse(text)
    assert result["tool"] == "repo.list_files"


def test_parser_provider_param():
    text = '{"tool":"git.status","parameters":{},"nonce":"p"}'
    r1 = ParserStrategies.parse(text, provider_id="qwen")
    r2 = ParserStrategies.parse(text, provider_id="deepseek")
    assert r1["tool"] == r2["tool"] == "git.status"


def test_build_preamble_includes_provider():
    preamble = build_preamble("run1", "nonce1", "task1", PROTOCOL_VERSION, provider="deepseek")
    assert "Provider: deepseek" in preamble
    assert "Run ID: run1" in preamble
    preamble_qwen = build_preamble("run1", "nonce1", "task1", PROTOCOL_VERSION, provider="qwen")
    assert "Provider: qwen" in preamble_qwen


def test_strip_provider_wrapper():
    raw = "<think>reasoning</think> Response 1 something Response 2"
    # strip_ab_comparison is part of pipeline, but provider wrapper should strip think
    stripped = ParserStrategies.strip_provider_wrapper(raw)
    assert "reasoning" not in stripped
