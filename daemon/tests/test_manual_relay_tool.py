"""Tests for execute_tool and manual_relay WebSocket handling."""
import json
import os
from pathlib import Path
import pytest
from daemon.qpp_daemon.tools.registry import execute_tool
from daemon.qpp_daemon.server import ServerApp
from starlette.testclient import TestClient


@pytest.fixture(autouse=True)
def mock_lock(monkeypatch):
    import qpp_daemon.singleton as s1
    from daemon.qpp_daemon import singleton as s2
    monkeypatch.setattr(s1.SingletonLock, "acquire", lambda self: True)
    monkeypatch.setattr(s1.SingletonLock, "release", lambda self: None)
    monkeypatch.setattr(s2.SingletonLock, "acquire", lambda self: True)
    monkeypatch.setattr(s2.SingletonLock, "release", lambda self: None)


def test_execute_tool_repo_read_file():
    # Because conftest isolates QPP_WORKSPACE to a temporary folder, ensure README.md exists there for testing
    ws_path = Path(os.environ.get("QPP_WORKSPACE", ".")).resolve()
    ws_path.mkdir(parents=True, exist_ok=True)
    readme_path = ws_path / "README.md"
    readme_path.write_text("# Qwen-PP\nTest README content", encoding="utf-8")

    result = execute_tool("repo.read_file", {"path": "README.md"})
    assert result.get("status") == "ok", f"execute_tool returned: {result}"
    assert "# Qwen-PP" in result["content"] or len(result["content"]) > 0


def test_execute_tool_repo_list_files():
    ws_path = Path(os.environ.get("QPP_WORKSPACE", ".")).resolve()
    ws_path.mkdir(parents=True, exist_ok=True)
    readme_path = ws_path / "README.md"
    readme_path.write_text("# Qwen-PP\nTest README content", encoding="utf-8")
    sub_dir = ws_path / "subdir"
    sub_dir.mkdir(parents=True, exist_ok=True)
    sub_file = sub_dir / "file.txt"
    sub_file.write_text("hello", encoding="utf-8")

    result = execute_tool("repo.list_files", {"path": "."})
    assert result.get("status") == "ok", f"execute_tool returned: {result}"
    assert "README.md" in result["files"]
    assert "subdir/file.txt" in result["files"]


def test_manual_relay_websocket():
    # Ensure README.md exists in QPP_WORKSPACE
    ws_path = Path(os.environ.get("QPP_WORKSPACE", ".")).resolve()
    ws_path.mkdir(parents=True, exist_ok=True)
    readme_path = ws_path / "README.md"
    readme_path.write_text("# Qwen-PP\nTest README content", encoding="utf-8")

    server = ServerApp()
    app = server.build_app()
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        welcome = websocket.receive_json()
        assert welcome.get("status") == "connected"
        # Send manual_relay tool call for repo.read_file
        tool_payload = {
            "tool": "repo.read_file",
            "parameters": {
                "path": "README.md"
            }
        }
        websocket.send_json({
            "type": "manual_relay",
            "text": json.dumps(tool_payload),
            "run_id": "test-run-123"
        })
        response = websocket.receive_json()
        assert response["type"] == "tool_result", f"Unexpected response: {response}"
        assert response["run_id"] == "test-run-123"
        assert response["tool"] == "repo.read_file"
        assert response["result"]["status"] == "ok"
        assert "# Qwen-PP" in response["result"]["content"]


def test_manual_relay_final_answer():
    server = ServerApp()
    app = server.build_app()
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        welcome = websocket.receive_json()
        assert welcome.get("status") == "connected"
        # Send manual_relay plain text that contains no tool call and raises ParseError
        websocket.send_json({
            "type": "manual_relay",
            "text": "This is a plain final answer from Qwen without any JSON tool blocks.",
            "run_id": "test-run-456"
        })
        response = websocket.receive_json()
        assert response["type"] == "final_answer", f"Unexpected response: {response}"
        assert response["run_id"] == "test-run-456"
        assert response["text"] == "This is a plain final answer from Qwen without any JSON tool blocks."


def test_response_observed_final_answer():
    server = ServerApp()
    app = server.build_app()
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        welcome = websocket.receive_json()
        assert welcome.get("status") == "connected"
        # Send response_observed plain text that contains no tool call and raises ParseError
        websocket.send_json({
            "type": "response_observed",
            "text": "This is a plain final answer from response_observed without any JSON tool blocks.",
            "run_id": "test-run-789"
        })
        response = websocket.receive_json()
        assert response["type"] == "final_answer", f"Unexpected response: {response}"
        assert response["run_id"] == "test-run-789"
        assert response["text"] == "This is a plain final answer from response_observed without any JSON tool blocks."


def test_execute_tool_all_metadata_and_stubs():
    from daemon.qpp_daemon.tools.registry import TOOL_METADATA, execute_tool

    expected_tools = [
        "repo.read_file", "repo.list_files", "repo.read_range", "repo.search_text",
        "repo.apply_patch", "git.status", "git.diff", "python.exec", "shell.run",
        "tests.run", "lint.run", "build.run", "typecheck.run",
        "memory.retrieve", "memory.recall", "memory.store", "memory.forget",
        "approval.request", "artifact.store", "artifact.get"
    ]
    for t in expected_tools:
        assert t in TOOL_METADATA, f"Missing {t} in TOOL_METADATA"

    # Test stubs return status error
    assert execute_tool("python.exec")["status"] == "error"
    assert execute_tool("shell.run")["status"] == "error"

    # Test approval request
    app_res = execute_tool("approval.request", {"tool": "python.exec"})
    assert app_res["status"] == "ok"
    assert "approval_id" in app_res


def test_execute_tool_range_search_git_memory_artifacts():
    ws_path = Path(os.environ.get("QPP_WORKSPACE", ".")).resolve()
    ws_path.mkdir(parents=True, exist_ok=True)
    f = ws_path / "lines.txt"
    f.write_text("line1\nline2\nline3\nline4\n", encoding="utf-8")

    # read_range
    range_res = execute_tool("repo.read_range", {"path": "lines.txt", "start": 2, "end": 3})
    assert range_res["status"] == "ok"
    assert range_res["content"] == "line2\nline3\n"

    # search_text
    search_res = execute_tool("repo.search_text", {"pattern": "line[23]", "path": "."})
    assert search_res["status"] == "ok"
    assert search_res["count"] >= 2

    # git.status & git.diff
    git_st = execute_tool("git.status")
    assert git_st["status"] in ("ok", "error")
    git_df = execute_tool("git.diff")
    assert git_df["status"] in ("ok", "error")

    # memory store -> retrieve -> forget
    store_res = execute_tool("memory.store", {"title": "Test Fact", "content": "The sky is blue."})
    assert store_res["status"] == "ok"
    entry_id = store_res["entry"]["id"]

    ret_res = execute_tool("memory.retrieve", {"id": entry_id})
    assert ret_res["status"] == "ok"
    assert len(ret_res["entries"]) == 1
    assert ret_res["entries"][0]["content"] == "The sky is blue."

    forget_res = execute_tool("memory.forget", {"id": entry_id})
    assert forget_res["status"] == "ok"
    assert forget_res["forgotten"] is True

    # artifact store -> get
    art_store = execute_tool("artifact.store", {"content": "hello artifact content", "metadata": {"tool": "test"}})
    assert art_store["status"] == "ok"
    art_hash = art_store["hash"]

    art_get = execute_tool("artifact.get", {"hash": art_hash})
    assert art_get["status"] == "ok"
    assert art_get["content"] == "hello artifact content"
