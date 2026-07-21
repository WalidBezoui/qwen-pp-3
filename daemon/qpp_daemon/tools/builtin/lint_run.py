"""Built-in verification tool: lint.run"""
from daemon.qpp_daemon.verification.engine import verify


def run(args: list[str] = None) -> dict:
    return verify("lint.run", args=args or []).__dict__
