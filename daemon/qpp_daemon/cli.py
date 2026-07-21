#!/usr/bin/env python3
"""Qwen-PP CLI: qppd start / stop / status / token / dashboard / doctor."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from qpp_daemon.config import load_config, ConfigError
from qpp_daemon.singleton import SingletonLock
from qpp_daemon.auth import generate_token


def cmd_start(args) -> int:
    from qpp_daemon.server import ServerApp
    cfg = load_config(args.config)
    app = ServerApp(cfg)
    print(f"Starting daemon on {cfg.daemon.host}:{cfg.daemon.port or 'random'}")
    # In a real daemon, we would daemonize; here we just start
    app.run()
    return 0


def cmd_stop(args) -> int:
    lock = SingletonLock()
    if not lock.acquire():
        # Lock held, meaning daemon is running; release it to signal stop
        pass
    # For simplicity: remove lock file
    try:
        lock_path = SingletonLock.__init__.__defaults__[0] if SingletonLock.__init__.__defaults__ else Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"
        # Actually let's just remove the file
        (Path.home() / ".qwen-pp" / "runtime" / "daemon.lock").unlink(missing_ok=True)
    except Exception as exc:
        print(f"Could not stop daemon: {exc}")
        return 1
    print("Daemon stop signal sent.")
    return 0


def cmd_status(args) -> int:
    lock_path = Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"
    runtime_path = Path.home() / ".qwen-pp" / "runtime" / "daemon.json"
    if lock_path.exists():
        print("Daemon status: running (lock held)")
    else:
        print("Daemon status: not running")
    if runtime_path.exists():
        data = json.loads(runtime_path.read_text())
        print(f"  PID: {data.get('pid')}")
        print(f"  Port: {data.get('port')}")
        print(f"  Version: {data.get('version')}")
    return 0


def cmd_token(args) -> int:
    cfg = load_config(args.config)
    token_obj = generate_token(cfg.auth)
    print(f"Token: {token_obj.token}")
    print(f"Expires: {token_obj.expiry}")
    return 0


def cmd_dashboard(args) -> int:
    cfg = load_config(args.config)
    runtime_path = Path.home() / ".qwen-pp" / "runtime" / "daemon.json"
    port = cfg.daemon.port
    if runtime_path.exists() and port == 0:
        data = json.loads(runtime_path.read_text())
        port = data.get("port")
    url = f"http://localhost:{port or '<random>'}/dashboard"
    print(f"Dashboard URL: {url}")
    return 0


def cmd_doctor(args) -> int:
    from qpp_daemon.config import load_config
    try:
        cfg = load_config(args.config)
        print("Config: OK")
    except ConfigError as exc:
        print(f"Config: ERROR - {exc}")
    # Check storage dirs
    from qpp_daemon.storage import DIRECTORIES
    for d in DIRECTORIES:
        if d.exists() and d.is_dir():
            print(f"Storage dir {d}: OK")
        else:
            print(f"Storage dir {d}: MISSING")
    # Check singleton lock
    lock_path = Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"
    print(f"Singleton lock file: {'HELD' if lock_path.exists() else 'FREE'}")
    # Check DB
    from qpp_daemon.db.models import init_engine
    db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
    try:
        engine = init_engine(str(db_path))
        print(f"SQLite DB: OK (path: {db_path})")
    except Exception as exc:
        print(f"SQLite DB: ERROR - {exc}")
    return 0


def doctor(args=None) -> int:
    if args is None:
        args = argparse.Namespace(config="configs/default.yaml")
    return cmd_doctor(args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qppd", description="Qwen-PP Daemon CLI")
    parser.add_argument("--config", default="configs/default.yaml", help="Config file path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("start", help="Start daemon")
    sub.add_parser("stop", help="Stop daemon")
    sub.add_parser("status", help="Daemon status")
    sub.add_parser("token", help="Generate/auth token")
    sub.add_parser("dashboard", help="Show dashboard URL")
    sub.add_parser("doctor", help="Run health checks")

    args = parser.parse_args(argv)
    if args.cmd == "start":
        return cmd_start(args)
    elif args.cmd == "stop":
        return cmd_stop(args)
    elif args.cmd == "status":
        return cmd_status(args)
    elif args.cmd == "token":
        return cmd_token(args)
    elif args.cmd == "dashboard":
        return cmd_dashboard(args)
    elif args.cmd == "doctor":
        return cmd_doctor(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
