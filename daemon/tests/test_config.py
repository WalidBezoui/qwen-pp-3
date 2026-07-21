"""Tests for config module."""
import pytest
from daemon.qpp_daemon.config import Config, ConfigError, load_config


def test_default_config():
    cfg = Config()
    assert cfg.system.protocol_version == "1.8"
    assert cfg.system.auto_send is False
    assert cfg.brain.default == "qwen"
    assert "qwen" in cfg.brain.supported
    assert "deepseek" in cfg.brain.supported
    assert cfg.brain.auto_detect is True


def test_load_config_default():
    cfg = load_config()
    assert isinstance(cfg, Config)
