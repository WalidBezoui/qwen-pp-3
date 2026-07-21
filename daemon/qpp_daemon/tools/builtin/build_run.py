"""Built-in verification tool: build.run"""
from qpp_daemon.verification.engine import verify


def run(args: list[str] = None) -> dict:
    return verify("build.run", args=args or []).__dict__
