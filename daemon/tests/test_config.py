"""Tests for config module."""
import pytest
from daemon.qpp_daemon.config import Config, ConfigError, load_config


def test_default_config():
    cfg = Config()
    assert cfg.system.protocol_version == "1.7"
    assert cfg.system.auto_send is False


def test_load_config_default():
    cfg = load_config()
    assert isinstance(cfg, Config)
