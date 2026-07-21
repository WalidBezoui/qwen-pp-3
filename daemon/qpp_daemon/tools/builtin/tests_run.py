"""Built-in verification tool: tests.run"""
from daemon.qpp_daemon.verification.engine import verify


def run(args: list[str] = None) -> dict:
    return verify("tests.run", args=args or []).__dict__
