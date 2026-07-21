from qpp_daemon.cli import doctor


def test_doctor():
    assert doctor() == 0
