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
