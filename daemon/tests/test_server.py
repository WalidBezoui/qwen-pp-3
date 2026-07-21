"""Basic server/app tests."""
import pytest
from daemon.qpp_daemon.server import ServerApp
from daemon.qpp_daemon.config import Config


def test_server_app_init():
    cfg = Config()
    app = ServerApp(cfg)
    assert app.config == cfg
