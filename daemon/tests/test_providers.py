"""Tests for v1.8 provider registry — Qwen + DeepSeek."""
from __future__ import annotations

from qpp_daemon.web_brain.providers import get_provider, detect_from_origin, list_providers, is_supported, get_supported_ids, get_match_patterns


def test_list_providers():
    provs = list_providers()
    ids = {p.id for p in provs}
    assert "qwen" in ids
    assert "deepseek" in ids
    assert len(provs) >= 2


def test_get_provider_qwen():
    p = get_provider("qwen")
    assert p.id == "qwen"
    assert "chat.qwen.ai" in p.origins[0]


def test_get_provider_deepseek():
    p = get_provider("deepseek")
    assert p.id == "deepseek"
    assert any("deepseek.com" in o for o in p.origins)


def test_get_provider_default_fallback():
    p = get_provider("unknown_provider_xyz")
    assert p.id == "qwen"  # backward compat fallback


def test_detect_from_origin_qwen():
    p = detect_from_origin("https://chat.qwen.ai/c/abc")
    assert p.id == "qwen"


def test_detect_from_origin_deepseek():
    assert detect_from_origin("https://chat.deepseek.com/").id == "deepseek"
    assert detect_from_origin("https://www.chat.deepseek.com/chat").id == "deepseek"
    assert detect_from_origin("https://chat.deepseek.com/?q=test").id == "deepseek"


def test_detect_from_origin_fallback():
    p = detect_from_origin("")
    assert p.id == "qwen"
    p2 = detect_from_origin("https://example.com")
    assert p2.id == "qwen"


def test_is_supported():
    assert is_supported("qwen") is True
    assert is_supported("deepseek") is True
    assert is_supported("claude") is False


def test_supported_ids():
    ids = get_supported_ids()
    assert "qwen" in ids
    assert "deepseek" in ids


def test_match_patterns():
    patterns = get_match_patterns()
    assert any("qwen.ai" in pat for pat in patterns)
    assert any("deepseek.com" in pat for pat in patterns)
    # No wildcard all_urls
    assert "<all_urls>" not in patterns


def test_provider_selectors_no_hashed_classes():
    # Ensure we don't anchor to hashed classnames like .f9bf7997
    import re
    for p in list_providers():
        for attr in ["textarea", "send_button", "response_container"]:
            selectors = getattr(p.selectors, attr, [])
            for sel in selectors:
                # Hashed class pattern: dot + 6-8 hex chars likely hash
                if re.match(r"^\.[a-f0-9]{6,8}$", sel):
                    assert False, f"Provider {p.id} selector {sel} looks like hashed classname — forbidden"
                # Also check for build-hash derived like .f9bf7997 inside selector
                assert "f9bf" not in sel.lower()  # example from prompt


def test_provider_tos_urls():
    for p in list_providers():
        assert p.tos_url.startswith("https://")
        assert "tos" in p.tos_url.lower() or "terms" in p.tos_url.lower()


def test_auto_send_defaults():
    qwen = get_provider("qwen")
    ds = get_provider("deepseek")
    # DeepSeek should have wider jitter due to stricter limits
    assert ds.auto_send_defaults["max_delay"] >= qwen.auto_send_defaults["max_delay"]
    assert ds.auto_send_defaults["min_delay"] >= 0
