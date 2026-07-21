"""Detect if sandbox (Docker) is available for verification execution."""
import shutil
from pathlib import Path


def is_sandbox_available() -> bool:
    return shutil.which("docker") is not None and Path("/var/run/docker.sock").exists()
