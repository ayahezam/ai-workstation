"""Doctor unit tests from recorded fixtures (6/12/24 GB, CPU-only, X11, Wayland)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from uwu.doctor.core import (
    DockerInfo,
    GpuInfo,
    SystemReport,
    recommend,
    recommend_tier,
    render_json,
    render_text,
)

FIX = Path(__file__).resolve().parents[1] / "evals" / "fixtures" / "doctor"

CASES = [
    ("vram-6-wayland.json", "vram-6", "wayland"),
    ("vram-6-x11.json", "vram-6", "x11"),
    ("vram-12-x11.json", "vram-12", "x11"),
    ("vram-24-x11.json", "vram-24", "x11"),
    ("cpu-only-x11.json", "cpu-only", "x11"),
    ("cpu-only-wayland.json", "cpu-only", "wayland"),
]


def _report(data: dict) -> SystemReport:
    gpu = GpuInfo(**data["gpu"]) if data["gpu"] else None
    return SystemReport(
        gpu=gpu,
        ram_gb=data["ram_gb"],
        session=data["session"],
        disk_free_gb=data["disk_free_gb"],
        docker=DockerInfo(**data["docker"]),
        graphics=data.get("graphics", ""),
        notes=data.get("notes", []),
    )


@pytest.mark.parametrize(("name", "tier", "session"), CASES)
def test_recommend_from_fixture(name, tier, session):
    report = _report(json.loads((FIX / name).read_text()))
    rec = recommend(report)
    assert rec["tier"] == tier
    assert rec["mode"] == "local"
    assert report.session == session


@pytest.mark.parametrize(
    ("vram", "tier"),
    [
        (None, "cpu-only"),
        (5.9, "cpu-only"),
        (6.0, "vram-6"),
        (11.9, "vram-6"),
        (12.0, "vram-12"),
        (23.9, "vram-12"),
        (24.0, "vram-24"),
    ],
)
def test_recommend_tier_boundaries(vram, tier):
    assert recommend_tier(vram) == tier


@pytest.mark.parametrize(("name", "tier", "_session"), CASES)
def test_render_json_roundtrip(name, tier, _session):
    report = _report(json.loads((FIX / name).read_text()))
    out = json.loads(render_json(report, recommend(report)))
    assert out["recommendation"]["tier"] == tier
    assert out["system"]["session"] == report.session


@pytest.mark.parametrize(("name", "_tier", "_session"), CASES)
def test_render_text_mentions_tier(name, _tier, _session):
    report = _report(json.loads((FIX / name).read_text()))
    text = render_text(report, recommend(report))
    assert "tier=" in text
    assert report.session in text


def test_doctor_cli_json(monkeypatch, capsys):
    import uwu.cli as cli

    fixture = json.loads((FIX / "vram-6-wayland.json").read_text())
    monkeypatch.setattr(cli, "collect", lambda: _report(fixture))
    assert cli.main(["doctor", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["recommendation"]["tier"] == "vram-6"
    assert out["system"]["session"] == "wayland"


def test_doctor_verify_local(capsys, monkeypatch):
    import uwu.cli as cli

    # Mock get_active_profiles to return local mode
    monkeypatch.setattr("uwu.config.profiles.get_active_profiles", lambda: ("local", "vram-6"))

    # Mock gateway_status to return not running
    monkeypatch.setattr(
        "uwu.gateway.gateway_status",
        lambda: {"running": False, "container": None, "endpoint": None},
    )

    # Ensure generated config dir exists but has no config (or local config)
    import shutil

    from uwu.gateway import GENERATED_DIR

    if GENERATED_DIR.exists():
        shutil.rmtree(GENERATED_DIR)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    # Should succeed (exit 0) for local mode with no cloud config
    assert cli.main(["doctor", "--verify-local"]) == 0
    captured = capsys.readouterr()
    assert "Local-mode guarantee VERIFIED" in captured.out
    assert "✓ mode" in captured.out
    assert "✓ config_no_cloud" in captured.out
