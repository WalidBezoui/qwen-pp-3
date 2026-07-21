"""Sandbox supervisor: Docker/Podman container execution with strict isolation."""
from __future__ import annotations

import os
import subprocess
import time
import tempfile
import shutil
from pathlib import Path
from typing import Optional

from daemon.qpp_daemon.config import load_config

DEFAULT_CONTAINER_OPTIONS = {
    "rm": True,
    "network": "none",
    "read_only": True,
    "user": "sandbox",
    "memory_limit": "512m",
    "cpu_limit": 2.0,
    "pids_limit": 64,
    "security_opt": "no-new-privileges:true",
    "cap_drop": "ALL",
}


def is_docker_available() -> bool:
    return shutil.which("docker") is not None and Path("/var/run/docker.sock").exists()


def is_podman_available() -> bool:
    return shutil.which("podman") is not None


def build_image_cmd() -> list[str]:
    if is_podman_available() and not is_docker_available():
        return ["podman", "build", "-t", "qwen-pp-sandbox:latest", "/workspace/sandbox/docker"]
    return ["docker", "build", "-t", "qwen-pp-sandbox:latest", "/workspace/sandbox/docker"]


class SandboxSupervisor:
    def __init__(self):
        self.docker_available = is_docker_available()
        self.podman_available = is_podman_available()
        self.runtime = "docker" if self.docker_available else ("podman" if self.podman_available else None)

    def health_check(self) -> dict:
        status = {
            "docker_available": self.docker_available,
            "podman_available": self.podman_available,
            "runtime": self.runtime,
            "healthy": self.runtime is not None,
        }
        if self.runtime:
            try:
                result = subprocess.run(
                    [self.runtime, "info", "--format", "{{.ServerVersion}}"],
                    capture_output=True,
                    timeout=5,
                )
                status["version"] = result.stdout.decode().strip() if result.returncode == 0 else "unknown"
            except Exception:
                status["version"] = "unknown"
        else:
            status["version"] = None
        return status

    def run(
        self,
        command: list[str],
        workspace_path: Path,
        artifacts_path: Path,
        timeout: int = 300,
        run_id: str = "",
        tool_call_id: str = "",
    ) -> dict:
        if self.runtime is None:
            return {
                "status": "sandbox_unavailable",
                "stdout": "",
                "stderr": "Sandbox runtime (docker or podman) is not available.",
                "exit_code": -1,
                "duration": 0.0,
                "labels_applied": False,
            }

        cmd = [
            self.runtime,
            "run",
            "--rm",
            "--network", "none",
            "--read-only",
            "--user", "sandbox",
            "--memory", DEFAULT_CONTAINER_OPTIONS["memory_limit"],
            "--cpus", str(DEFAULT_CONTAINER_OPTIONS["cpu_limit"]),
            "--pids-limit", str(DEFAULT_CONTAINER_OPTIONS["pids_limit"]),
            "--security-opt", DEFAULT_CONTAINER_OPTIONS["security_opt"],
            "--cap-drop", DEFAULT_CONTAINER_OPTIONS["cap_drop"],
            "--label", f"qpp.run_id={run_id}",
            "--label", f"qpp.tool_call_id={tool_call_id}",
            "-v", f"{str(workspace_path.resolve())}:/workspace:rw",
            "-v", f"{str(artifacts_path.resolve())}:/artifacts:rw",
            "-w", "/workspace",
            "qwen-pp-sandbox:latest",
        ] + command

        start = time.time()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            duration = time.time() - start
            stdout_text = proc.stdout or ""
            stderr_text = proc.stderr or ""
            exit_code = proc.returncode
        except subprocess.TimeoutExpired as exc:
            duration = time.time() - start
            stdout_text = exc.stdout or ""
            stderr_text = exc.stderr or ""
            exit_code = -1
            stdout_text += "\n[TIMEOUT]"
        except Exception as exc:
            duration = time.time() - start
            stdout_text = ""
            stderr_text = str(exc)
            exit_code = -1

        return {
            "status": "sandbox_completed" if exit_code == 0 else "sandbox_failed",
            "stdout": stdout_text,
            "stderr": stderr_text,
            "exit_code": exit_code,
            "duration": duration,
            "labels_applied": True,
        }
