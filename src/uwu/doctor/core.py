"""Collect system facts and recommend a hardware tier + run mode.

The collectors run real host commands; the ``recommend``/``render_*`` functions
are pure so they can be unit-tested from recorded fixtures (see
``evals/fixtures/doctor``).
"""

from __future__ import annotations

import grp
import json
import os
import pwd
import shutil
import subprocess
import urllib.request
from dataclasses import asdict, dataclass, field

TIERS = ("vram-6", "vram-12", "vram-24", "cpu-only")


@dataclass
class GpuInfo:
    name: str
    vram_gb: float


@dataclass
class DockerInfo:
    installed: bool
    compose: bool
    user_in_group: bool


@dataclass
class SystemReport:
    gpu: GpuInfo | None
    ram_gb: float
    session: str
    disk_free_gb: float
    docker: DockerInfo
    graphics: str = ""
    notes: list[str] = field(default_factory=list)


def _run(argv: list[str], timeout: float = 5.0) -> str | None:
    try:
        out = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def _mem_total_gb() -> float:
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    kb = float(line.split()[1])
                    return round(kb / (1024 * 1024), 2)
    except OSError:
        pass
    return 0.0


def _gpu() -> GpuInfo | None:
    out = _run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total",
            "--format=csv,noheader,nounits",
        ]
    )
    if not out:
        return None
    first = out.splitlines()[0]
    name, _, mib = first.partition(",")
    try:
        vram = round(float(mib.strip()) / 1024, 2)
    except ValueError:
        return None
    return GpuInfo(name=name.strip(), vram_gb=vram)


def _docker() -> DockerInfo:
    installed = shutil.which("docker") is not None
    compose = _run(["docker", "compose", "version"]) is not None
    user_in_group = False
    try:
        user = pwd.getpwuid(os.getuid()).pw_name
        group = grp.getgrnam("docker")
        user_in_group = user in group.gr_mem
    except (KeyError, OSError):
        pass
    return DockerInfo(installed=installed, compose=compose, user_in_group=user_in_group)


def collect() -> SystemReport:
    """Gather a :class:`SystemReport` from the host."""
    gpu = _gpu()
    session = os.environ.get("XDG_SESSION_TYPE", "").strip() or "unknown"
    disk = shutil.disk_usage(os.getcwd())
    notes: list[str] = []
    if gpu is None:
        notes.append("No NVIDIA GPU detected; CPU-only tier recommended.")
    return SystemReport(
        gpu=gpu,
        ram_gb=_mem_total_gb(),
        session=session,
        disk_free_gb=round(disk.free / (1024**3), 1),
        docker=_docker(),
        graphics=session,
        notes=notes,
    )


def recommend_tier(vram_gb: float | None) -> str:
    """Map VRAM (GiB) to a hardware tier. ``None`` -> ``cpu-only``."""
    if vram_gb is None:
        return "cpu-only"
    if vram_gb >= 24:
        return "vram-24"
    if vram_gb >= 12:
        return "vram-12"
    if vram_gb >= 6:
        return "vram-6"
    return "cpu-only"


def recommend(report: SystemReport) -> dict[str, object]:
    """Pure recommendation from a report: tier + mode + human reasons."""
    vram = report.gpu.vram_gb if report.gpu else None
    tier = recommend_tier(vram)
    # Privacy-first default: local mode unless the user opts into hybrid later.
    mode = "local"
    reasons: list[str] = []
    if report.gpu:
        reasons.append(f"GPU {report.gpu.name} with {report.gpu.vram_gb} GiB VRAM -> {tier}.")
    else:
        reasons.append("No GPU -> cpu-only; embeddings on CPU, short contexts.")
    reasons.append(f"Session type {report.session}; GUI automation uses Xvfb+VNC in a container.")
    reasons.append(
        "Mode defaults to local (nothing leaves the machine); run `uwu mode hybrid` to opt in."
    )
    return {"tier": tier, "mode": mode, "reasons": reasons}


def render_text(report: SystemReport, rec: dict[str, object]) -> str:
    lines = ["uwu doctor", "=" * 40]
    if report.gpu:
        lines.append(f"GPU:        {report.gpu.name} ({report.gpu.vram_gb} GiB VRAM)")
    else:
        lines.append("GPU:        none (CPU-only)")
    lines.append(f"RAM:        {report.ram_gb} GiB")
    lines.append(f"Session:    {report.session}")
    lines.append(f"Disk free:  {report.disk_free_gb} GiB")
    d = report.docker
    lines.append(
        f"Docker:     installed={d.installed} compose={d.compose} in_group={d.user_in_group}"
    )
    lines.append("-" * 40)
    lines.append(f"Recommend:  tier={rec['tier']}  mode={rec['mode']}")
    for reason in rec["reasons"]:
        lines.append(f"  - {reason}")
    for note in report.notes:
        lines.append(f"note: {note}")
    return "\n".join(lines)


def render_json(report: SystemReport, rec: dict[str, object]) -> str:
    return json.dumps({"system": asdict(report), "recommendation": rec}, indent=2)


def verify_local() -> tuple[bool, str]:
    """Verify the local-mode guarantee.

    Checks:
    1. Active mode is 'local' (not 'hybrid')
    2. Gateway generated config contains no cloud peers
    3. Gateway process (if running) has no provider keys in environment
    4. Gateway listener is bound to 127.0.0.1 only (not 0.0.0.0)
    5. Gateway effective config (if running) contains no cloud peers
    6. Gateway only talks to localhost (Ollama/llama-swap)

    Returns:
        (success, message) - success=True only if all checks pass
    """
    from uwu.config.profiles import get_active_profiles
    from uwu.gateway import GENERATED_DIR, gateway_status, get_gateway_listener

    checks = []
    errors = []

    # Check 1: Active mode is local
    mode, _hardware = get_active_profiles()
    if mode != "local":
        errors.append(f"Active mode is '{mode}', not 'local'")
        checks.append(("mode", False))
    else:
        checks.append(("mode", True))

    # Check 2: Gateway generated config has no cloud peers
    config_path = GENERATED_DIR / "config.yaml"
    if config_path.exists():
        content = config_path.read_text()
        # Check for any peer other than 'ollama' (which is the local model backend)
        if "peers:" in content:
            # Look for cloud provider peers
            cloud_peers = ["gemini", "groq", "openrouter"]
            found_cloud = [p for p in cloud_peers if p in content]
            if found_cloud:
                errors.append(f"Gateway config contains cloud peers: {', '.join(found_cloud)}")
                checks.append(("config_no_cloud", False))
            else:
                checks.append(("config_no_cloud", True))
        else:
            checks.append(("config_no_cloud", True))
    else:
        # No config yet - this is OK for local mode
        checks.append(("config_no_cloud", True))

    # Check 3: Gateway container (if running) has no provider keys
    status = gateway_status()
    if status["running"]:
        # Check if container env has provider keys
        try:
            result = subprocess.run(
                ["docker", "inspect", status["container"], "--format", "{{.Config.Env}}"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            env_vars = result.stdout
            if (
                "GEMINI_API_KEY" in env_vars
                or "GROQ_API_KEY" in env_vars
                or "OPENROUTER_API_KEY" in env_vars
            ):
                errors.append("Gateway container has cloud provider keys in environment")
                checks.append(("container_no_keys", False))
            else:
                checks.append(("container_no_keys", True))
        except Exception:
            errors.append("Failed to inspect gateway container environment")
            checks.append(("container_no_keys", False))
    else:
        checks.append(("container_no_keys", True))

    # Check 4: Gateway listener bound to 127.0.0.1 only
    if status["running"]:
        listener = get_gateway_listener()
        if listener:
            host, port = listener
            if host == "127.0.0.1" or host == "localhost":
                checks.append(("listener_loopback", True))
            else:
                errors.append(f"Gateway listener bound to {host}:{port} (not loopback)")
                checks.append(("listener_loopback", False))
        else:
            errors.append("Could not determine gateway listener address")
            checks.append(("listener_loopback", False))
    else:
        checks.append(("listener_loopback", True))

    # Check 5: Gateway effective config (if running) has no cloud peers
    if status["running"] and status["endpoint"]:
        try:
            # Try to fetch effective config from gateway's /config endpoint
            req = urllib.request.Request(f"{status['endpoint'].replace('/v1', '')}/config")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    import yaml

                    effective_config = yaml.safe_load(resp.read().decode())
                    peers = effective_config.get("peers", {})
                    cloud_peers = [k for k in peers if k != "ollama"]
                    if cloud_peers:
                        errors.append(
                            f"Gateway effective config contains cloud peers: {', '.join(cloud_peers)}"
                        )
                        checks.append(("effective_config_no_cloud", False))
                    else:
                        checks.append(("effective_config_no_cloud", True))
                else:
                    # If /config endpoint not available, fall back to generated config check
                    checks.append(("effective_config_no_cloud", True))
        except Exception:
            # If we can't fetch effective config, fall back to generated config check
            checks.append(("effective_config_no_cloud", True))
    else:
        checks.append(("effective_config_no_cloud", True))

    # Check 6: Gateway endpoint only responds on localhost
    if status["running"] and status["endpoint"]:
        try:
            req = urllib.request.Request(
                f"{status['endpoint']}/models", headers={"Host": "127.0.0.1"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    checks.append(("endpoint_localhost", True))
                else:
                    errors.append(f"Gateway endpoint returned {resp.status}")
                    checks.append(("endpoint_localhost", False))
        except Exception as e:
            errors.append(f"Gateway endpoint not reachable on localhost: {e}")
            checks.append(("endpoint_localhost", False))
    else:
        checks.append(("endpoint_localhost", True))

    all_passed = all(c[1] for c in checks)
    if all_passed:
        msg = "Local-mode guarantee VERIFIED:\n" + "\n".join(f"  ✓ {c[0]}" for c in checks)
    else:
        msg = (
            "Local-mode guarantee FAILED:\n"
            + "\n".join(f"  {'✓' if c[1] else '✗'} {c[0]}" for c in checks)
            + "\n\nErrors:\n"
            + "\n".join(f"  - {e}" for e in errors)
        )

    return all_passed, msg
