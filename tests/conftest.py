"""Pytest configuration and fixtures."""

from __future__ import annotations

import pytest

from uwu.config.profiles import ACTIVE_PROFILE_FILE, get_active_profiles, set_active_profiles


@pytest.fixture(autouse=True)
def isolate_active_profiles():
    """Ensure active profiles are reset before and after each test."""
    # Save original
    original = None
    if ACTIVE_PROFILE_FILE.exists():
        original = ACTIVE_PROFILE_FILE.read_text().strip()

    # Set default for test
    set_active_profiles("local", "vram-6")

    yield

    # Restore original
    if original:
        ACTIVE_PROFILE_FILE.write_text(original + "\n")
    else:
        ACTIVE_PROFILE_FILE.unlink(missing_ok=True)


@pytest.fixture
def mock_server_port():
    """Provide a free port for mock server."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        yield s.getsockname()[1]


@pytest.fixture
def temp_workstation(tmp_path):
    """Create a temporary project with .workstation.yaml."""
    from uwu.init import init_project

    init_project(tmp_path)
    return tmp_path
