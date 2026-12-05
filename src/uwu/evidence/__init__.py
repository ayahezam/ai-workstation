"""Shared evidence recorder (C4) and output capping (C2)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import yaml

OUTPUT_CAP = 8192


def cap_output(
    text: str,
    cap: int = OUTPUT_CAP,
    run_dir: Path | None = None,
    name: str = "output",
) -> str:
    """Cap ``text`` to ``cap`` **bytes**, saving the full output under ``runs/``.

    When ``run_dir`` is given the full text is written to
    ``run_dir/logs/<name>.log`` and the truncation marker carries that real path.
    The returned string (text + marker) never exceeds ``cap`` UTF-8 bytes.
    """
    data = text.encode("utf-8")
    if len(data) <= cap:
        return text
    if run_dir is not None:
        logs = Path(run_dir) / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        path = logs / f"{name}.log"
        path.write_text(text)
        marker = f"\n...[truncated; full output: {path}]"
    else:
        marker = "\n...[truncated; full output: see runs/]"
    keep = max(0, cap - len(marker.encode("utf-8")))
    return data[:keep].decode("utf-8", errors="ignore") + marker


def _runs_root(project_root: Path) -> Path:
    return project_root / "runs"


def start_run(
    project_root: Path,
    task: str,
    client: dict[str, str] | None = None,
    models_used: list[str] | None = None,
) -> str:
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
        "models_used": models_used or [],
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
    step_type: str = "tool",
    cmd: str | None = None,
    screenshot_file: str | None = None,
    screenshot_caption: str | None = None,
    screenshot_verified: bool | None = None,
) -> None:
    """Append a schema-valid step (``n`` + ``type``) to the run manifest.

    Args:
        project_root: Project root directory.
        run_id: Run identifier.
        tool: Tool name (e.g., "notebook.run_cell").
        inputs: Tool inputs.
        output: Tool output (will be saved to logs/step-N.log).
        status: "ok" or "error".
        step_type: One of "command", "screenshot", "tool", "note".
        cmd: Command string (required for step_type="command").
        screenshot_file: Screenshot file path relative to project_root (required for step_type="screenshot").
        screenshot_caption: Caption for screenshot (required for step_type="screenshot").
        screenshot_verified: Whether screenshot is verified (for step_type="screenshot").
    """
    run_dir = _runs_root(project_root) / run_id
    manifest_path = run_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text()) if manifest_path.exists() else {}
    steps = manifest.get("steps", [])
    n = len(steps) + 1

    step: dict[str, Any] = {"n": n, "type": step_type}

    if step_type == "command":
        if cmd is None:
            raise ValueError("cmd required for command step")
        step["cmd"] = cmd
        step["exit"] = 0 if status == "ok" else 1
        if output is not None:
            log_path = run_dir / "logs" / f"step-{n}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(output)
            step["log"] = str(log_path.relative_to(project_root))

    elif step_type == "screenshot":
        if screenshot_file is None or screenshot_caption is None:
            raise ValueError("file and caption required for screenshot step")
        step["file"] = screenshot_file
        step["caption"] = screenshot_caption
        step["verified"] = screenshot_verified if screenshot_verified is not None else False

    elif step_type == "tool":
        step["text"] = f"{tool} {json.dumps(inputs or {}, sort_keys=True)}"
        step["verified"] = status == "ok"
        if output is not None:
            log_path = run_dir / "logs" / f"step-{n}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(output)
            step["log"] = str(log_path.relative_to(project_root))

    elif step_type == "note":
        if output is None:
            raise ValueError("text required for note step")
        step["text"] = output

    else:
        raise ValueError(f"invalid step_type: {step_type}")

    steps.append(step)
    manifest["steps"] = steps
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False))


def add_claim(
    project_root: Path,
    run_id: str,
    text: str,
    evidence: list[str],
) -> None:
    """Add a claim backed by evidence paths to the run manifest."""
    run_dir = _runs_root(project_root) / run_id
    manifest_path = run_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text()) if manifest_path.exists() else {}
    claims = manifest.get("claims", [])
    claims.append({"text": text, "evidence": evidence})
    manifest["claims"] = claims
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False))


def add_models_used(
    project_root: Path,
    run_id: str,
    models: list[str],
) -> None:
    """Add models used to the run manifest (deduplicated)."""
    run_dir = _runs_root(project_root) / run_id
    manifest_path = run_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text()) if manifest_path.exists() else {}
    existing = set(manifest.get("models_used", []))
    for m in models:
        existing.add(m)
    manifest["models_used"] = sorted(existing)
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False))


def record_screenshot(
    project_root: Path,
    run_id: str,
    file: str,
    caption: str,
    verified: bool = False,
) -> None:
    """Record a screenshot step (alias for record_step with type=screenshot)."""
    record_step(
        project_root,
        run_id,
        tool="screenshot",
        step_type="screenshot",
        screenshot_file=file,
        screenshot_caption=caption,
        screenshot_verified=verified,
    )


def validate_manifest(project_root: Path, run_id: str, schema: dict) -> list[str]:
    import jsonschema

    manifest_path = _runs_root(project_root) / run_id / "manifest.yaml"
    instance = yaml.safe_load(manifest_path.read_text())
    errors = []
    for e in jsonschema.Draft202012Validator(schema).iter_errors(instance):
        errors.append(f"{e.json_path}: {e.message}")
    return errors


def load_evidence_schema() -> dict:
    """Load schemas/evidence-1.json from the repo root."""
    import os

    cwd = Path.cwd()
    for parent in [cwd, *list(cwd.parents)]:
        candidate = parent / "schemas" / "evidence-1.json"
        if candidate.exists():
            return json.loads(candidate.read_text())
    return json.loads(
        Path(os.environ["UWU_REPO_ROOT"]).joinpath("schemas/evidence-1.json").read_text()
    )
