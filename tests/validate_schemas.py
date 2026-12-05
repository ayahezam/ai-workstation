"""Validate Orion schemas and fixtures against their JSON schemas.

Run in CI (``python -m tests.validate_schemas``) and locally. Validates:
- ``templates/.workstation.yaml`` against ``workstation-yaml-1``
- ``profiles/**/*.yaml`` against ``profile-1`` (none until M2)
- ``evals/fixtures/evidence/*.json`` against ``evidence-1``

Exits non-zero on any validation error.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"


def _load_schema(name: str) -> dict:
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def _validate(label: str, schema: dict, instance: object) -> list[str]:
    errors = sorted(Draft202012Validator(schema).iter_errors(instance), key=lambda e: e.path)
    out: list[str] = []
    for err in errors:
        loc = "/".join(str(p) for p in err.path) or "<root>"
        out.append(f"{label}: {loc}: {err.message}")
    return out


def main() -> int:
    workstation = _load_schema("workstation-yaml-1.json")
    profile = _load_schema("profile-1.json")
    evidence = _load_schema("evidence-1.json")
    manifest = _load_schema("manifest-1.json")

    problems: list[str] = []
    checked = 0

    ws = ROOT / "templates" / ".workstation.yaml"
    if ws.is_file():
        checked += 1
        problems += _validate(
            str(ws.relative_to(ROOT)), workstation, yaml.safe_load(ws.read_text())
        )

    for path in sorted((ROOT / "profiles").rglob("*.yaml")):
        checked += 1
        problems += _validate(
            str(path.relative_to(ROOT)), profile, yaml.safe_load(path.read_text())
        )

    for path in sorted((ROOT / "evals" / "fixtures" / "evidence").glob("*.json")):
        checked += 1
        problems += _validate(str(path.relative_to(ROOT)), evidence, json.loads(path.read_text()))

    for path in sorted((ROOT / "mcp").rglob("manifest.yaml")):
        checked += 1
        problems += _validate(
            str(path.relative_to(ROOT)), manifest, yaml.safe_load(path.read_text())
        )

    if problems:
        print(f"validate_schemas: {len(problems)} error(s) across {checked} file(s):")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"validate_schemas: OK ({checked} file(s) validated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
