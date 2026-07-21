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
    print(f"Starting daemon on {cfg.daemon.host}:{cfg.daemon.port or 'random'} (protocol {cfg.system.protocol_version}, brain default={cfg.brain.default})")
    app.run()
    return 0


def cmd_stop(args) -> int:
    lock = SingletonLock()
    if not lock.acquire():
        pass
    try:
        lock_path = SingletonLock.__init__.__defaults__[0] if SingletonLock.__init__.__defaults__ else Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"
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
        print(f"  Protocol: {data.get('protocol_version')}")
        print(f"  Providers: {data.get('supported_providers')}")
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
        print(f"Config: OK (protocol {cfg.system.protocol_version}, brain default={cfg.brain.default}, supported={cfg.brain.supported})")
    except ConfigError as exc:
        print(f"Config: ERROR - {exc}")
    from qpp_daemon.storage import DIRECTORIES
    for d in DIRECTORIES:
        if d.exists() and d.is_dir():
            print(f"Storage dir {d}: OK")
        else:
            print(f"Storage dir {d}: MISSING")
    lock_path = Path.home() / ".qwen-pp" / "runtime" / "daemon.lock"
    print(f"Singleton lock file: {'HELD' if lock_path.exists() else 'FREE'}")
    from qpp_daemon.db.models import init_engine
    db_path = Path.home() / ".qwen-pp" / "db" / "qpp.db"
    try:
        engine = init_engine(str(db_path))
        print(f"SQLite DB: OK (path: {db_path})")
        import sqlite3
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute("SELECT provider FROM runs LIMIT 1")
            print("DB runs.provider column: OK (v1.8)")
        except sqlite3.OperationalError:
            print("DB runs.provider column: MISSING — run alembic upgrade or recreate DB")
        conn.close()
    except Exception as exc:
        print(f"SQLite DB: ERROR - {exc}")
    try:
        from qpp_daemon.web_brain.providers import list_providers
        provs = list_providers()
        print(f"Providers registry: {len(provs)} providers")
        for p in provs:
            print(f"  - {p.id}: {p.display_name} origins={p.origins} tos={p.tos_url} auto_send={p.auto_send_defaults}")
    except Exception as exc:
        print(f"Providers registry: ERROR - {exc}")
    try:
        from qpp_daemon.web_brain.parser import clean_thinking_tags
        sample = "<think>reasoning</think> {\"tool\":\"repo.list_files\",\"parameters\":{}}"
        cleaned = clean_thinking_tags(sample)
        if '"tool"' in cleaned and 'reasoning' not in cleaned:
            print("Parser think-tag stripping: OK")
        else:
            print("Parser think-tag stripping: FAIL")
    except Exception as exc:
        print(f"Parser think-tag stripping: ERROR - {exc}")
    try:
        from qpp_daemon.web_brain.prompt_builder import build_prompt
        pkt = build_prompt("test-run", "test task", provider_id="deepseek")
        if "Provider: deepseek" in pkt.get("prompt", "") and pkt.get("provider") == "deepseek":
            print("Prompt builder provider-aware: OK")
        else:
            print("Prompt builder provider-aware: FAIL")
    except Exception as exc:
        print(f"Prompt builder provider-aware: ERROR - {exc}")
    print("\nDoctor suggestions:")
    print("- If selectors broken, open https://chat.qwen.ai and https://chat.deepseek.com and run window.qppDoctor() in console")
    print("- For auto-send, set per-provider: QPP_AUTO_SEND_CONFIRMED_QWEN=true or QPP_AUTO_SEND_CONFIRMED_DEEPSEEK=true")
    print("- Verify ToS: Qwen https://chat.qwen.ai/tos and DeepSeek https://www.deepseek.com/terms")
    return 0


def doctor(args=None) -> int:
    if args is None:
        args = argparse.Namespace(config="configs/default.yaml")
    return cmd_doctor(args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qppd", description="QPP Daemon CLI v1.8 multi-brain")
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
