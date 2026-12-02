"""`uwu init` — scaffold a user project with Orion config and folders."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

_FILES = (".workstation.yaml", "AGENTS.md")
_DIRS = ("runs", "evals/results", "local")


def templates_dir() -> Path:
    """Locate the bundled templates directory.

    Resolution order: ``$UWU_TEMPLATES_DIR`` override, the repo-root
    ``templates/`` next to the package (editable/`uv run` installs), then
    package data (``uwu/templates``) for wheel installs.
    """
    override = os.environ.get("UWU_TEMPLATES_DIR")
    if override:
        return Path(override)
    repo_root = Path(__file__).resolve().parents[2] / "templates"
    if repo_root.is_dir():
        return repo_root
    from importlib import resources

    return Path(str(resources.files("uwu"))) / "templates"


def init_project(root: Path, force: bool = False) -> list[str]:
    """Create Orion files/folders under *root*. Returns human-readable actions."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    src = templates_dir()
    actions: list[str] = []

    for name in _FILES:
        dest = root / name
        if dest.exists() and not force:
            actions.append(f"skip  {name} (exists; use --force to overwrite)")
            continue
        shutil.copyfile(src / name, dest)
        actions.append(f"write {name}")

    for name in _DIRS:
        dest = root / name
        if dest.is_dir():
            actions.append(f"skip  {name}/ (exists)")
            continue
        dest.mkdir(parents=True, exist_ok=True)
        actions.append(f"mkdir {name}/")

    return actions
