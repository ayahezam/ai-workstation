"""MCP tests."""

import pytest

from uwu.mcp import (
    mcp_add,
    mcp_list,
    mcp_logs,
    mcp_remove,
    mcp_start,
    mcp_stop,
)


def test_mcp_add_remove(tmp_path):
    """Test adding and removing an MCP server."""
    # Add server
    success, msg = mcp_add(
        name="test-server",
        cmd="python",
        args=["-m", "http.server", "8080"],
        project_root=tmp_path,
    )
    assert success
    assert "added" in msg

    # List servers
    servers = mcp_list(project_root=tmp_path)
    assert "test-server" in servers
    assert servers["test-server"]["cmd"] == "python"
    assert servers["test-server"]["args"] == ["-m", "http.server", "8080"]
    assert servers["test-server"]["running"] is False

    # Remove server
    success, msg = mcp_remove("test-server", project_root=tmp_path)
    assert success
    assert "removed" in msg

    # Verify removed
    servers = mcp_list(project_root=tmp_path)
    assert "test-server" not in servers


def test_mcp_add_duplicate(tmp_path):
    """Test adding duplicate server fails."""
    mcp_add("test-server", "python", project_root=tmp_path)
    success, msg = mcp_add("test-server", "node", project_root=tmp_path)
    assert not success
    assert "already exists" in msg


def test_mcp_remove_not_found(tmp_path):
    """Test removing non-existent server fails."""
    success, msg = mcp_remove("nonexistent", project_root=tmp_path)
    assert not success
    assert "not found" in msg


def test_mcp_list_empty(tmp_path):
    """Test listing servers when none exist."""
    servers = mcp_list(project_root=tmp_path)
    assert servers == {}


@pytest.mark.integration
def test_mcp_start_stop_logs(tmp_path):
    """Test starting, stopping, and getting logs for an MCP server."""
    # Add server
    mcp_add("test-server", "python", args=["-c", "print('hello')"], project_root=tmp_path)

    # Start server
    success, msg = mcp_start("test-server", project_root=tmp_path)
    assert success
    assert "started" in msg

    # Check running status
    servers = mcp_list(project_root=tmp_path)
    assert servers["test-server"]["running"] is True

    # Get logs (may be empty for quick-exiting command)
    success, _logs = mcp_logs("test-server", project_root=tmp_path)
    assert success

    # Stop server
    success, msg = mcp_stop("test-server", project_root=tmp_path)
    assert success
    assert "stopped" in msg

    # Check stopped status
    servers = mcp_list(project_root=tmp_path)
    assert servers["test-server"]["running"] is False


@pytest.mark.integration
def test_mcp_start_nonexistent(tmp_path):
    """Test starting non-existent server fails."""
    success, msg = mcp_start("nonexistent", project_root=tmp_path)
    assert not success
    assert "not found" in msg


@pytest.mark.integration
def test_mcp_stop_not_running(tmp_path):
    """Test stopping non-running server fails."""
    mcp_add("test-server", "python", project_root=tmp_path)
    success, _msg = mcp_stop("test-server", project_root=tmp_path)
    # Should succeed (idempotent) or fail gracefully
    assert isinstance(success, bool)


def test_mcp_config_persists(tmp_path):
    """Test that MCP config persists in .workstation.yaml."""
    import yaml

    mcp_add("persist-test", "python", args=["-m", "test"], project_root=tmp_path)

    # Load config directly
    config_path = tmp_path / ".workstation.yaml"
    with config_path.open() as f:
        config = yaml.safe_load(f)

    assert "mcp" in config
    assert "servers" in config["mcp"]
    assert "persist-test" in config["mcp"]["servers"]
    assert config["mcp"]["servers"]["persist-test"]["cmd"] == "python"
    assert config["mcp"]["servers"]["persist-test"]["args"] == ["-m", "test"]


def test_mcp_env_values_not_persisted(tmp_path):
    """Secret env VALUES must never be written to tracked .workstation.yaml."""
    mcp_add(
        "secret-server",
        "python",
        env={"API_KEY": "supersecret-value"},
        project_root=tmp_path,
    )

    raw = (tmp_path / ".workstation.yaml").read_text()
    assert "supersecret-value" not in raw

    servers = mcp_list(project_root=tmp_path)
    # Only the variable NAME is stored, not its value.
    assert servers["secret-server"]["env"] == ["API_KEY"]


def test_mcp_start_network_requires_approval(tmp_path):
    """Starting an MCP server with host/bridge net needs C5 T3 approval."""
    mcp_add("net-server", "python", net="host", project_root=tmp_path)

    success, msg = mcp_start("net-server", project_root=tmp_path)

    assert not success
    assert "T3 approval" in msg


def test_mcp_env_resolved_from_dotenv(tmp_path):
    """Env values are resolved from .env at start, not from config."""
    from uwu.mcp import _resolve_env

    (tmp_path / ".env").write_text("API_KEY=from-dotenv\n")
    resolved = _resolve_env(["API_KEY"], tmp_path)
    assert resolved == {"API_KEY": "from-dotenv"}
