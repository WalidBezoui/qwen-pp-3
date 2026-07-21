#!/usr/bin/env python3
"""Qwen-PP Daemon entry point."""
from __future__ import annotations

import sys

# Delegate to CLI for subcommands
def main(argv: list[str] | None = None) -> int:
    from daemon.qpp_daemon.cli import main as cli_main
    return cli_main(argv)

if __name__ == "__main__":
    sys.exit(main())
