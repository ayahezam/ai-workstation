"""Profile loading and validation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import jsonschema
import yaml


def _find_repo_root() -> Path:
    """Find the repository root by looking for schemas/ directory."""
    cwd = Path.cwd()
    # Check current directory and parents for schemas/
    for parent in [cwd, *list(cwd.parents)]:
        if (parent / "schemas" / "profile-1.json").exists():
            return parent
    # Fallback: use UWU_REPO_ROOT env var or cwd
    return Path(os.environ.get("UWU_REPO_ROOT", cwd))


def _repo_root() -> Path:
    """Get the repository root (cached)."""
    if not hasattr(_repo_root, "_cached"):
        _repo_root._cached = _find_repo_root()
    return _repo_root._cached


def _load_schema() -> dict[str, Any]:
    """Load the profile JSON schema."""
    schema_file = _repo_root() / "schemas" / "profile-1.json"
    with schema_file.open() as f:
        return yaml.safe_load(f)


PROFILES_DIR = _repo_root() / "profiles"
ACTIVE_PROFILE_FILE = PROFILES_DIR / ".active"


def validate_profile(profile_path: Path) -> tuple[bool, str]:
    """Validate a profile YAML against the schema."""
    schema = _load_schema()
    with profile_path.open() as f:
        profile = yaml.safe_load(f)
    try:
        jsonschema.validate(profile, schema)
        return True, "Valid"
    except jsonschema.ValidationError as e:
        return False, str(e)


def load_profile(profile_path: Path) -> dict[str, Any]:
    """Load and validate a profile."""
    valid, msg = validate_profile(profile_path)
    if not valid:
        raise ValueError(f"Invalid profile {profile_path}: {msg}")
    with profile_path.open() as f:
        return yaml.safe_load(f)


def load_mode_profile(mode: str) -> dict[str, Any]:
    """Load a mode profile (local|hybrid)."""
    profile_path = PROFILES_DIR / "modes" / f"{mode}.yaml"
    return load_profile(profile_path)


def load_hardware_profile(tier: str) -> dict[str, Any]:
    """Load a hardware profile (vram-6|vram-12|vram-24|cpu-only)."""
    profile_path = PROFILES_DIR / "hardware" / f"{tier}.yaml"
    return load_profile(profile_path)


def get_active_profiles() -> tuple[str, str]:
    """Get the currently active mode and hardware tier.

    Reads from profiles/.active (format: "mode:hardware") or falls back
    to defaults (local:vram-6).
    """
    if ACTIVE_PROFILE_FILE.exists():
        content = ACTIVE_PROFILE_FILE.read_text().strip()
        if ":" in content:
            mode, hardware = content.split(":", 1)
            return mode, hardware
    # Defaults
    return "local", "vram-6"


def set_active_profiles(mode: str, hardware: str) -> None:
    """Set the active mode and hardware tier."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    ACTIVE_PROFILE_FILE.write_text(f"{mode}:{hardware}\n")


def list_available_modes() -> list[str]:
    """List available mode profiles."""
    modes_dir = PROFILES_DIR / "modes"
    if not modes_dir.exists():
        return []
    return [f.stem for f in modes_dir.glob("*.yaml")]


def list_available_hardware() -> list[str]:
    """List available hardware profiles."""
    hardware_dir = PROFILES_DIR / "hardware"
    if not hardware_dir.exists():
        return []
    return [f.stem for f in hardware_dir.glob("*.yaml")]
