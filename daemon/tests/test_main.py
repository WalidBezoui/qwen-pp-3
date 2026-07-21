import pytest
from qpp_daemon.main import main


def test_main_dev():
    assert main(["status"]) == 0
