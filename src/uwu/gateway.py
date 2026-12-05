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
ENV_FILE = _repo_root() / ".env"

# C1 endpoint. llama-swap has no `listen` config key, so the address is passed
# on the command line (`-listen`). Loopback only (D7 hardening).
GATEWAY_HOST = "127.0.0.1"
GATEWAY_PORT = 4000
GATEWAY_LISTEN = f"{GATEWAY_HOST}:{GATEWAY_PORT}"
GATEWAY_ENDPOINT = f"http://{GATEWAY_LISTEN}/v1"


def _load_env_file() -> dict[str, str]:
    """Load environment variables from .env file."""
    env_vars = {}
    if ENV_FILE.exists():
        with ENV_FILE.open() as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env_vars[key.strip()] = value.strip()
    return env_vars


def _load_providers() -> dict[str, Any]:
    """Load provider configurations from providers.yaml."""
    if not PROVIDERS_FILE.exists():
        return {}
    with PROVIDERS_FILE.open() as f:
        return yaml.safe_load(f) or {}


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

    # Pre-format provider apiKeys for template (use env var references, not values)
    formatted_providers = {}
    for name, provider in providers.items():
        formatted_providers[name] = dict(provider)
        key_env = provider["api_key_env"]
        # Use environment variable reference - actual value loaded at container runtime
        formatted_providers[name]["api_key_formatted"] = f"${{env.{key_env}}}"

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
    """Validate llama-swap config by running validation in container.

    Returns:
        (success, output)
    """
    try:
        result = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-v",
                f"{config_path}:/config.yaml:ro",
                "ghcr.io/mostlygeek/llama-swap:cpu",
                "-config",
                "/config.yaml",
                "-validate",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result.returncode == 0, result.stdout + result.stderr
    except FileNotFoundError:
        return False, "docker not found"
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


def _get_gpu_flags(hardware: str) -> list[str]:
    """Docker GPU flags for hardware tier.

    The gateway only *proxies* to Ollama (which performs GPU inference), so it
    never runs a local inference server and needs no GPU access. Returning no
    flags keeps the container's isolation tight (no --gpus) for every tier.
    """
    return []


def _get_container_image(hardware: str) -> str:
    """Container image for the gateway.

    A CPU image is sufficient for every tier because llama-swap only proxies to
    Ollama; this also avoids pulling a multi-GB CUDA image. Local llama.cpp
    backends (future) can opt into a CUDA image.
    """
    return "ghcr.io/mostlygeek/llama-swap:cpu"


def start_gateway_container(config_path: Path, hardware: str | None = None) -> tuple[bool, str]:
    """Start the llama-swap gateway container (hardened)."""
    container_name = get_gateway_container_name()

    # Stop existing if running
    if gateway_container_running():
        stop_gateway_container()

    # Ensure config exists
    if not config_path.exists():
        return False, f"Config not found: {config_path}"

    # Load active profiles for hardware tier
    if hardware is None:
        _, hardware = get_active_profiles()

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
    ]

    # Add GPU flags for GPU tiers
    cmd.extend(_get_gpu_flags(hardware))

    # Environment for API keys (from .env or host env). Only non-empty values
    # are passed so local mode carries no provider key names at all (C1/D7).
    env_vars = _load_env_file()
    for key in ["GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "LLAMA_SWAP_KEY"]:
        value = env_vars.get(key) or os.environ.get(key, "")
        if value:
            cmd.extend(["-e", f"{key}={value}"])

    cmd.extend(
        [
            _get_container_image(hardware),  # Hardware-appropriate image
            "-config",
            "/config.yaml",
            "-listen",
            GATEWAY_LISTEN,  # loopback only (no `listen` config key in llama-swap)
        ]
    )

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
        "endpoint": GATEWAY_ENDPOINT if running else None,
    }


def get_gateway_listener() -> tuple[str, int] | None:
    """Get the actual listener address of the running gateway container.

    Returns (host, port) or None if not running/not accessible.
    """
    if not gateway_container_running():
        return None

    try:
        # Use ss to check what the gateway process is listening on
        # With host networking, we can check from host
        result = subprocess.run(
            ["ss", "-ltnp"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in result.stdout.splitlines():
            if "llama-swap" in line or f":{GATEWAY_PORT}" in line:
                parts = line.split()
                # ss columns: State Recv-Q Send-Q Local-Address:Port Peer-Address:Port [Process]
                if len(parts) >= 4:
                    addr = parts[3]
                    if addr.startswith("127.0.0.1:") or addr.startswith("localhost:"):
                        port = int(addr.split(":")[-1])
                        return ("127.0.0.1", port)
                    elif (
                        addr.startswith("0.0.0.0:")
                        or addr.startswith(":::")
                        or addr.startswith("[::]:")
                    ):
                        port = int(addr.split(":")[-1])
                        return ("0.0.0.0", port)
        # Fallback: assume configured address
        return ("127.0.0.1", 4000)
    except Exception:
        return None
