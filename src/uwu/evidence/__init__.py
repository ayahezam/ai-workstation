"""Shared evidence recorder (C4)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml


def _runs_root(project_root: Path) -> Path:
    return project_root / "runs"


def start_run(project_root: Path, task: str, client: dict[str, str] | None = None) -> str:
    run_id = uuid.uuid4().hex[:12]
    run_dir = _runs_root(project_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(exist_ok=True)
    (run_dir / "screenshots").mkdir(exist_ok=True)
    manifest = {
        "schema": "evidence/1",
        "run_id": run_id,
        "task": task,
        "client": client or {"name": "uwu", "version": "0.1.0"},
        "models_used": [],
        "steps": [],
        "claims": [],
    }
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    return run_id


def record_step(
    project_root: Path,
    run_id: str,
    tool: str,
    inputs: dict[str, Any] | None = None,
    output: str | None = None,
    status: str = "ok",
) -> None:
    run_dir = _runs_root(project_root) / run_id
    manifest_path = run_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text()) if manifest_path.exists() else {}
    step = {
        "index": len(manifest.get("steps", [])),
        "tool": tool,
        "inputs": inputs or {},
        "status": status,
        "timestamp": datetime.now(UTC).isoformat(),
    }
    if output is not None:
        log_path = run_dir / "logs" / f"step-{step['index']}.log"
        log_path.write_text(output)
        step["log"] = str(log_path.relative_to(project_root))
    manifest.setdefault("steps", []).append(step)
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False))


def validate_manifest(project_root: Path, run_id: str, schema: dict) -> list[str]:
    import jsonschema

    manifest_path = _runs_root(project_root) / run_id / "manifest.yaml"
    instance = yaml.safe_load(manifest_path.read_text())
    errors = []
    for e in jsonschema.Draft202012Validator(schema).iter_errors(instance):
        errors.append(f"{e.json_path}: {e.message}")
    return errors
