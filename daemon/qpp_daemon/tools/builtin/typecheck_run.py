"""Built-in verification tool: typecheck.run"""
from daemon.qpp_daemon.verification.engine import verify


def run(args: list[str] = None) -> dict:
    return verify("typecheck.run", args=args or []).__dict__
