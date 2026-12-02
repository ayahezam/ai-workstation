"""Gateway configuration generation for llama-swap."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader

from uwu.config.profiles import (
    _repo_root,
    get_active_profiles,
    load_hardware_profile,
    load_mode_profile,
)

TEMPLATE_DIR = _repo_root() / "gateway" / "templates"
GENERATED_DIR = _repo_root() / "gateway" / "generated"
PROVIDERS_FILE = _repo_root() / "gateway" / "providers.yaml"


def _load_providers() -> dict[str, Any]:
    """Load provider configurations from providers.yaml."""
    if not PROVIDERS_FILE.exists():
        return {}
    with PROVIDERS_FILE.open() as f:
        return yaml.safe_load(f) or {}


def _get_env_var(name: str) -> str | None:
    """Get environment variable, checking .env if needed."""
    return os.environ.get(name)


def generate_gateway_config(mode: str | None = None, hardware: str | None = None) -> Path:
    """Generate llama-swap config from active profiles.

    Args:
        mode: Override mode (local|hybrid). If None, reads from active profiles.
        hardware: Override hardware tier. If None, reads from active profiles.

    Returns:
        Path to the generated config file.
    """
    # Load active profiles
    active_mode, active_hardware = get_active_profiles()
    mode = mode or active_mode
    hardware = hardware or active_hardware

    load_mode_profile(mode)
    hardware_profile = load_hardware_profile(hardware)
    providers = _load_providers() if mode == "hybrid" else {}

    # Pre-format provider apiKeys for template
    formatted_providers = {}
    for name, provider in providers.items():
        formatted_providers[name] = dict(provider)
        formatted_providers[name]["api_key_formatted"] = f"${{env.{provider['api_key_env']}}}"

    # Prepare template context
    context = {
        "mode": mode,
        "hardware": hardware,
        "hardware_aliases": hardware_profile.get("aliases", {}),
        "providers": formatted_providers,
    }

    # Render template
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("llama-swap-config.yaml.j2")
    rendered = template.render(**context)

    # Write generated config
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    output_path = GENERATED_DIR / "config.yaml"
    output_path.write_text(rendered)

    return output_path


def validate_config(config_path: Path) -> tuple[bool, str]:
    """Validate llama-swap config using `llama-swap -validate`.

    Returns:
        (success, output)
    """
    try:
        result = subprocess.run(
            ["llama-swap", "-config", str(config_path), "-validate"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return result.returncode == 0, result.stdout + result.stderr
    except FileNotFoundError:
        return False, "llama-swap not found in PATH"
    except subprocess.TimeoutExpired:
        return False, "Validation timed out"


def get_gateway_container_name() -> str:
    """Get the Docker container name for the gateway."""
    return "uwu-gateway"


def gateway_container_running() -> bool:
    """Check if the gateway container is running."""
    try:
        result = subprocess.run(
            [
                "docker",
                "ps",
                "--filter",
                f"name={get_gateway_container_name()}",
                "--format",
                "{{.Names}}",
            ],
            capture_output=True,
            text=True,
        )
        return get_gateway_container_name() in result.stdout
    except Exception:
        return False


def start_gateway_container(config_path: Path) -> tuple[bool, str]:
    """Start the llama-swap gateway container (hardened)."""
    container_name = get_gateway_container_name()

    # Stop existing if running
    if gateway_container_running():
        stop_gateway_container()

    # Ensure config exists
    if not config_path.exists():
        return False, f"Config not found: {config_path}"

    # Prepare Docker run command with hardening
    cmd = [
        "docker",
        "run",
        "-d",
        "--name",
        container_name,
        "--network",
        "host",  # Host networking to reach Ollama on 127.0.0.1
        "--read-only",  # Read-only root filesystem
        "--user",
        "1000:1000",  # Non-root user
        "--security-opt",
        "no-new-privileges:true",
        "--cap-drop",
        "ALL",
        "--tmpfs",
        "/tmp:noexec,nosuid,size=100m",
        "--tmpfs",
        "/var/run:noexec,nosuid,size=10m",
        "-v",
        f"{config_path}:/config.yaml:ro",  # Mount generated config read-only
        # Environment for API keys (loaded from host .env)
        "-e",
        "GEMINI_API_KEY",
        "-e",
        "GROQ_API_KEY",
        "-e",
        "OPENROUTER_API_KEY",
        "-e",
        "LLAMA_SWAP_KEY",
        "ghcr.io/mostlygeek/llama-swap:v277",  # Pinned version
        "-config",
        "/config.yaml",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            return False, f"Failed to start container: {result.stderr}"
        return True, f"Gateway container started: {container_name}"
    except subprocess.TimeoutExpired:
        return False, "Container start timed out"
    except Exception as e:
        return False, f"Error starting container: {e}"


def stop_gateway_container() -> tuple[bool, str]:
    """Stop the gateway container."""
    container_name = get_gateway_container_name()
    try:
        result = subprocess.run(
            ["docker", "stop", container_name],
            capture_output=True,
            text=True,
            timeout=30,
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
        return True, f"Gateway container stopped: {container_name}"
    except Exception as e:
        return False, f"Error stopping container: {e}"


def gateway_status() -> dict[str, Any]:
    """Get gateway status."""
    running = gateway_container_running()
    active_mode, active_hardware = get_active_profiles()
    config_path = GENERATED_DIR / "config.yaml"

    return {
        "running": running,
        "container": get_gateway_container_name() if running else None,
        "mode": active_mode,
        "hardware": active_hardware,
        "config_exists": config_path.exists(),
        "config_path": str(config_path),
        "endpoint": "http://127.0.0.1:4000/v1" if running else None,
    }
