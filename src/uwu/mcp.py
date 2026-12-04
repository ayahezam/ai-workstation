"""MCP server management (M3)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import yaml

from uwu.sandbox import container_user


def _load_workstation_config(project_root: Path) -> dict[str, Any]:
    """Load .workstation.yaml from project root."""
    config_path = project_root / ".workstation.yaml"
    if not config_path.exists():
        return {}
    with config_path.open() as f:
        return yaml.safe_load(f) or {}


def _save_workstation_config(project_root: Path, config: dict[str, Any]) -> None:
    """Save .workstation.yaml to project root."""
    config_path = project_root / ".workstation.yaml"
    with config_path.open("w") as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)


def _get_mcp_config(project_root: Path) -> dict[str, Any]:
    """Get MCP configuration from .workstation.yaml."""
    config = _load_workstation_config(project_root)
    return config.get("mcp", {"servers": {}})


def _get_sandbox_defaults(project_root: Path) -> dict[str, Any]:
    """Get sandbox defaults from .workstation.yaml."""
    config = _load_workstation_config(project_root)
    sandbox = config.get("sandbox", {})
    return {
        "default_lang": sandbox.get("default_lang", "python"),
        "default_cpus": sandbox.get("default_cpus", 2),
        "default_mem_gb": sandbox.get("default_mem_gb", 4),
        "default_net": sandbox.get("default_net", "none"),
        "allow_write": sandbox.get("allow_write", []),
        "default_env": sandbox.get("default_env", {}),
    }


def _get_mcp_container_name(server_name: str) -> str:
    """Get Docker container name for MCP server."""
    return f"uwu-mcp-{server_name}"


def _is_mcp_running(server_name: str) -> bool:
    """Check if MCP server container is running."""
    container_name = _get_mcp_container_name(server_name)
    try:
        result = subprocess.run(
            [
                "docker",
                "ps",
                "--filter",
                f"name={container_name}",
                "--format",
                "{{.Names}}",
            ],
            capture_output=True,
            text=True,
        )
        return container_name in result.stdout
    except Exception:
        return False


def mcp_add(
    name: str,
    cmd: str,
    args: list[str] | None = None,
    env: dict[str, str] | None = None,
    lang: str | None = None,
    cpus: float | None = None,
    mem_gb: float | None = None,
    net: str | None = None,
    allow_write: list[str] | None = None,
    project_root: Path | None = None,
) -> tuple[bool, str]:
    """Add an MCP server definition to .workstation.yaml."""
    if project_root is None:
        project_root = Path.cwd()

    config = _load_workstation_config(project_root)
    if "mcp" not in config:
        config["mcp"] = {"servers": {}}
    if "servers" not in config["mcp"]:
        config["mcp"]["servers"] = {}

    if name in config["mcp"]["servers"]:
        return False, f"MCP server '{name}' already exists"

    sandbox_defaults = _get_sandbox_defaults(project_root)

    server_config = {
        "cmd": cmd,
        "args": args or [],
        "env": env or {},
        "lang": lang or sandbox_defaults["default_lang"],
        "cpus": cpus if cpus is not None else sandbox_defaults["default_cpus"],
        "mem_gb": mem_gb if mem_gb is not None else sandbox_defaults["default_mem_gb"],
        "net": net or sandbox_defaults["default_net"],
        "allow_write": allow_write or sandbox_defaults["allow_write"],
    }

    config["mcp"]["servers"][name] = server_config
    _save_workstation_config(project_root, config)

    return True, f"MCP server '{name}' added"


def mcp_remove(name: str, project_root: Path | None = None) -> tuple[bool, str]:
    """Remove an MCP server definition from .workstation.yaml."""
    if project_root is None:
        project_root = Path.cwd()

    config = _load_workstation_config(project_root)
    servers = config.get("mcp", {}).get("servers", {})

    if name not in servers:
        return False, f"MCP server '{name}' not found"

    # Stop if running
    if _is_mcp_running(name):
        mcp_stop(name, project_root)

    del servers[name]
    _save_workstation_config(project_root, config)

    return True, f"MCP server '{name}' removed"


def mcp_list(project_root: Path | None = None) -> dict[str, dict[str, Any]]:
    """List all MCP servers."""
    if project_root is None:
        project_root = Path.cwd()

    servers = _get_mcp_config(project_root).get("servers", {})
    result = {}
    for name, server in servers.items():
        result[name] = {**server, "running": _is_mcp_running(name)}
    return result


def mcp_start(
    name: str,
    project_root: Path | None = None,
) -> tuple[bool, str]:
    """Start an MCP server in a sandbox container."""
    if project_root is None:
        project_root = Path.cwd()

    servers = _get_mcp_config(project_root).get("servers", {})
    if name not in servers:
        return False, f"MCP server '{name}' not found"

    if _is_mcp_running(name):
        return False, f"MCP server '{name}' is already running"

    server = servers[name]
    workspace_root = _resolve_workspace_root(project_root)

    # Build command
    full_cmd = [server["cmd"], *server.get("args", [])]

    # Build Docker command with hardening (same as sandbox)
    container_name = _get_mcp_container_name(name)
    image = _get_docker_image(server.get("lang", "python"))

    cmd = [
        "docker",
        "run",
        "-d",
        "--name",
        container_name,
        "--read-only",
        "--user",
        container_user(),
        "--security-opt",
        "no-new-privileges:true",
        "--cap-drop",
        "ALL",
        "--cpus",
        str(server.get("cpus", 1)),
        "--memory",
        f"{server.get('mem_gb', 2)}g",
        "--memory-swap",
        f"{server.get('mem_gb', 2)}g",
        "--tmpfs",
        "/tmp:noexec,nosuid,size=100m",
        "--tmpfs",
        "/var/run:noexec,nosuid,size=10m",
    ]

    # Network mode
    net = server.get("net", "none")
    if net == "none":
        cmd.extend(["--network", "none"])
    elif net == "host":
        cmd.extend(["--network", "host"])
    else:
        cmd.extend(["--network", "bridge"])

    # Bind mounts for allow_write
    for path in server.get("allow_write", []):
        src = (workspace_root / path).resolve()
        try:
            src.relative_to(workspace_root)
        except ValueError:
            return False, f"Path {path} escapes workspace_root"
        if src.exists():
            cmd.extend(["-v", f"{src}:{src}:rw"])
        else:
            src.parent.mkdir(parents=True, exist_ok=True)
            src.touch()
            cmd.extend(["-v", f"{src}:{src}:rw"])

    # Environment variables
    for key, value in server.get("env", {}).items():
        cmd.extend(["-e", f"{key}={value}"])

    # Working directory
    cmd.extend(["-w", str(workspace_root)])

    cmd.extend([image, *full_cmd])

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return False, f"Failed to start MCP server: {result.stderr}"
        return True, f"MCP server '{name}' started"
    except subprocess.TimeoutExpired:
        return False, "MCP server start timed out"
    except FileNotFoundError:
        return False, "Docker not found"
    except Exception as e:
        return False, f"Error starting MCP server: {e}"


def mcp_stop(name: str, project_root: Path | None = None) -> tuple[bool, str]:
    """Stop an MCP server container."""
    if project_root is None:
        project_root = Path.cwd()

    container_name = _get_mcp_container_name(name)

    try:
        result = subprocess.run(
            ["docker", "stop", container_name],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0 and "No such container" not in result.stderr:
            return False, f"Failed to stop container: {result.stderr}"
        # Remove container
        subprocess.run(
            ["docker", "rm", "-f", container_name],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return True, f"MCP server '{name}' stopped"
    except Exception as e:
        return False, f"Error stopping MCP server: {e}"


def mcp_logs(name: str, lines: int = 100, project_root: Path | None = None) -> tuple[bool, str]:
    """Get logs from an MCP server container."""
    if project_root is None:
        project_root = Path.cwd()

    container_name = _get_mcp_container_name(name)

    try:
        result = subprocess.run(
            ["docker", "logs", "--tail", str(lines), container_name],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, result.stderr
        return True, result.stdout
    except Exception as e:
        return False, f"Error getting logs: {e}"


def _get_docker_image(lang: str) -> str:
    """Get Docker image for language."""
    images = {
        "python": "python:3.12-slim",
        "node": "node:22-slim",
        "bash": "ubuntu:24.04",
    }
    return images.get(lang, "python:3.12-slim")


def _resolve_workspace_root(project_root: Path) -> Path:
    """Resolve workspace_root from .workstation.yaml."""
    config = _load_workstation_config(project_root)
    workspace_root = config.get("workspace_root", ".")
    return (project_root / workspace_root).resolve()
