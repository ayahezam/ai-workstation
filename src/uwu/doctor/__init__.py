"""Hardware/session doctor for Orion (`uwu doctor`)."""

from __future__ import annotations

from uwu.doctor.core import (
    SystemReport,
    collect,
    recommend,
    recommend_tier,
    render_json,
    render_text,
    verify_local,
)

__all__ = [
    "SystemReport",
    "collect",
    "recommend",
    "recommend_tier",
    "render_json",
    "render_text",
    "verify_local",
]
