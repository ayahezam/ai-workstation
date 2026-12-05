"""Sandbox containers for ephemeral code execution (M3)."""

from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path
from typing import Any

from uwu.evidence import OUTPUT_CAP, cap_output


def truncate_output(text: str, cap: int = OUTPUT_CAP, full_log_path: str | None = None) -> str:
    """Backward-compatible wrapper around :func:`uwu.evidence.cap_output`."""
    return cap_output(text, cap)


def container_user() -> str:
    """Return the host UID:GID for container --user.

    Bind-mounted host files are owned by the host user; running the container as
    that same UID:GID keeps them writable while preserving non-root hardening.
    Falls back to 1000:1000 when the host is root.
    """
    uid = getattr(os, "getuid", lambda: 1000)()
    gid = getattr(os, "getgid", lambda: 1000)()
    if uid == 0:
        uid, gid = 1000, 1000
    return f"{uid}:{gid}"


def _repo_root() -> Path:
    """Find the repository root."""
    cwd = Path.cwd()
    for parent in [cwd, *list(cwd.parents)]:
        if (parent / "schemas" / "profile-1.json").exists():
            return parent
    return Path(os.environ.get("UWU_REPO_ROOT", cwd))


def _load_workstation_config(project_root: Path) -> dict[str, Any]:
    """Load .workstation.yaml from project root."""
    config_path = project_root / ".workstation.yaml"
    if not config_path.exists():
        return {}
    import yaml

    with config_path.open() as f:
        return yaml.safe_load(f) or {}


def _get_sandbox_config(project_root: Path) -> dict[str, Any]:
    """Get sandbox configuration with defaults."""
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


def _get_docker_image(lang: str) -> str:
    """Get Docker image for language."""
    images = {
        "python": "uwu-sandbox:latest",
        "node": "node:22-slim",
        "bash": "ubuntu:24.04",
    }
    return images.get(lang, "uwu-sandbox:latest")


def _get_entrypoint(lang: str, code: str) -> list[str]:
    """Get entrypoint command for language."""
    entrypoints = {
        "python": ["python", "-c", code],
        "node": ["node", "-e", code],
        "bash": ["bash", "-c", code],
    }
    return entrypoints.get(lang, ["python", "-c", code])


def resolve_workspace_root(project_root: Path) -> Path:
    """Resolve workspace_root from .workstation.yaml, confined to project_root.

    A malicious or mistaken ``workspace_root`` (absolute path or ``..``) must not
    let ``allow_write`` mounts escape the project, so the result is always clamped
    within ``project_root``.
    """
    config = _load_workstation_config(project_root)
    workspace_root = config.get("workspace_root", ".")
    project_root = project_root.resolve()
    resolved = (project_root / workspace_root).resolve()
    try:
        resolved.relative_to(project_root)
    except ValueError:
        return project_root
    return resolved


def run_sandbox(
    code: str,
    lang: str | None = None,
    cpus: float | None = None,
    mem_gb: float | None = None,
    net: str | None = None,
    allow_write: list[str] | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 60,
    project_root: Path | None = None,
    approve_network: bool = False,
    run_id: str | None = None,
) -> tuple[int, str, str]:
    """Run code in an ephemeral hardened sandbox container.

    Returns:
        (exit_code, stdout, stderr)
    """
    if project_root is None:
        project_root = Path.cwd()

    sandbox_config = _get_sandbox_config(project_root)
    workspace_root = resolve_workspace_root(project_root)

    lang = lang or sandbox_config["default_lang"]
    cpus = cpus if cpus is not None else sandbox_config["default_cpus"]
    mem_gb = mem_gb if mem_gb is not None else sandbox_config["default_mem_gb"]
    net = net or sandbox_config["default_net"]
    allow_write = allow_write or sandbox_config["allow_write"]
    default_env = sandbox_config["default_env"]
    env = {**default_env, **(env or {})}

    # Validate language
    if lang not in ("python", "node", "bash"):
        return 1, "", f"Unsupported language: {lang}"

    # Validate network mode
    if net not in ("none", "host", "bridge"):
        return 1, "", f"Invalid network mode: {net}"

    # C5 T3 gate: host/bridge networking needs explicit approval.
    if net in ("host", "bridge") and not approve_network:
        return (
            1,
            "",
            f"Network mode '{net}' requires T3 approval; "
            "re-run with approve_network=True (uwu sandbox run --approve-network)",
        )

    # Build Docker command with hardening
    container_name = f"uwu-sandbox-{uuid.uuid4().hex[:8]}"
    image = _get_docker_image(lang)
    entrypoint = _get_entrypoint(lang, code)

    cmd = [
        "docker",
        "run",
        "--rm",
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
        str(cpus),
        "--memory",
        f"{mem_gb}g",
        "--memory-swap",
        f"{mem_gb}g",
        "--tmpfs",
        "/tmp:noexec,nosuid,size=100m",
        "--tmpfs",
        "/var/run:noexec,nosuid,size=10m",
    ]

    # Network mode
    if net == "none":
        cmd.extend(["--network", "none"])
    elif net == "host":
        cmd.extend(["--network", "host"])
    else:  # bridge
        cmd.extend(["--network", "bridge"])

    # Bind mounts for allow_write
    for path in allow_write:
        src = (workspace_root / path).resolve()
        # Security: ensure path is within workspace_root
        try:
            src.relative_to(workspace_root)
        except ValueError:
            return 1, "", f"Path {path} escapes workspace_root"
        if src.exists():
            cmd.extend(["-v", f"{src}:{src}:rw"])
        else:
            # Create parent dirs if needed
            src.parent.mkdir(parents=True, exist_ok=True)
            src.touch()
            cmd.extend(["-v", f"{src}:{src}:rw"])

    # Environment variables
    for key, value in env.items():
        cmd.extend(["-e", f"{key}={value}"])

    # Working directory
    cmd.extend(["-w", str(workspace_root)])

    cmd.extend([image, *entrypoint])

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if run_id is None:
            run_id = uuid.uuid4().hex[:12]
        run_dir = project_root / "runs" / run_id
        stdout = cap_output(result.stdout, run_dir=run_dir, name=f"{container_name}-stdout")
        stderr = cap_output(result.stderr, run_dir=run_dir, name=f"{container_name}-stderr")
        return result.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        # Try to kill the container
        subprocess.run(["docker", "kill", container_name], capture_output=True)
        return 124, "", f"Sandbox timed out after {timeout}s"
    except FileNotFoundError:
        return 1, "", "Docker not found"
    except Exception as e:
        return 1, "", f"Sandbox error: {e}"


def get_sandbox_config(project_root: Path | None = None) -> dict[str, Any]:
    """Get effective sandbox configuration for display."""
    if project_root is None:
        project_root = Path.cwd()
    return _get_sandbox_config(project_root)
