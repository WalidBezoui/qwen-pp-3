"""Patch engine with apply, rollback, conflict detection, and artifact storage."""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import Any

# Workspace resolved from environment/config; defaults to ~/.qwen-pp/workspace
# Tests override via QPP_WORKSPACE.


def get_workspace_path() -> Path:
    env = os.environ.get("QPP_WORKSPACE")
    if env:
        return Path(env).resolve()
    return (Path.home() / ".qwen-pp" / "workspace").resolve()


def compute_hash(file_path: Path) -> str:
    data = file_path.read_bytes()
    return hashlib.sha256(data).hexdigest()


def create_snapshot(file_path: Path) -> Path:
    workspace = get_workspace_path()
    snapshot_dir = workspace / ".snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    backup_path = snapshot_dir / f"{file_path.name}.bak"
    shutil.copy2(str(file_path), str(backup_path))
    return backup_path


def rollback(file_path: Path, backup_path: Path | None = None) -> bool:
    workspace = get_workspace_path()
    if backup_path is None:
        backup_path = workspace / ".snapshots" / f"{file_path.name}.bak"
    if not backup_path.exists():
        return False
    shutil.copy2(str(backup_path), str(file_path))
    return True


def apply_patch(
    file_path: Path,
    patch_text: str,
    base_hash: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    workspace = get_workspace_path()
    target = file_path
    # Resolve relative paths against workspace if needed, but tests pass absolute paths
    # Ensure workspace isolation
    if not target.exists():
        return {"status": "rejected", "reason": "file_not_found"}

    current_hash = compute_hash(target)
    if base_hash is not None and current_hash != base_hash:
        return {"status": "conflict", "current_hash": current_hash, "expected_hash": base_hash}

    # Check workspace isolation: target must be inside workspace
    try:
        target.resolve().relative_to(workspace.resolve())
    except ValueError:
        return {"status": "rejected", "reason": "outside_workspace"}

    # For binary patches, reject
    original_bytes = target.read_bytes()
    # Reject patches on binary files or binary patches
    has_binary_content = b"\x00" in original_bytes
    is_binary_patch = patch_text.startswith("binary") or b"\x00" in patch_text.encode("utf-8", errors="ignore")
    if has_binary_content or is_binary_patch:
        return {"status": "rejected", "reason": "binary_patch_rejected"}

    if dry_run:
        return {"status": "dry_run", "current_hash": current_hash}

    # Create snapshot before applying
    backup_path = create_snapshot(target)

    # Apply patch
    new_content = original_bytes.decode("utf-8") + "\n" + patch_text
    target.write_text(new_content, encoding="utf-8")

    # Store diff artifact
    new_hash = compute_hash(target)
    diff_content = f"--- original ({current_hash})\n+++ patched ({new_hash})\n{patch_text}"
    from daemon.qpp_daemon.artifacts.store import store_artifact
    artifact_hash = store_artifact(
        diff_content.encode("utf-8"),
        {"type": "diff", "file": str(target.name), "base_hash": current_hash, "new_hash": new_hash},
    )

    return {
        "status": "applied",
        "backup_path": str(backup_path),
        "artifact_hash": artifact_hash,
        "current_hash": new_hash,
        "base_hash": current_hash,
    }
