"""Test fixtures setting workspace isolation for patch engine tests."""
import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolate_workspace(tmp_path: Path, monkeypatch):
    """Set QPP_WORKSPACE to tmp_path for all patch engine tests."""
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("QPP_WORKSPACE", str(workspace))
    # Change cwd so .qpp.yaml loader uses tmp_path
    monkeypatch.chdir(str(tmp_path))
    # Create minimal .qpp.yaml in tmp_path
    qpp_config = tmp_path / ".qpp.yaml"
    qpp_config.write_text("commands:\n  tests.run: \"echo test_pass\"\n  lint.run: \"echo lint_pass\"\n  typecheck.run: \"echo typecheck_pass\"\n  build.run: \"echo build_pass\"\n")
    yield workspace
    # Cleanup handled by pytest tmp_path
