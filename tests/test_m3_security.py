import os
import tempfile
from pathlib import Path

from src.uwu.sandbox import OUTPUT_CAP, truncate_output


def test_truncate_output():
    big = "a" * (OUTPUT_CAP + 100)
    out = truncate_output(big)
    assert len(out) <= OUTPUT_CAP + 60
    assert "truncated" in out


def test_denied_filename():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        os.environ["UWU_WORKSPACE_ROOT"] = d
        try:
            _confined(".env")
            raised = False
        except ValueError:
            raised = True
        assert raised


def test_path_traversal():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        os.environ["UWU_WORKSPACE_ROOT"] = d
        try:
            _confined("../etc/passwd")
            raised = False
        except ValueError:
            raised = True
        assert raised


def test_symlink_escape():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        outside = Path(tempfile.mkdtemp())
        link = root / "link"
        link.symlink_to(outside)
        os.environ["UWU_WORKSPACE_ROOT"] = str(root)
        try:
            _confined("link/secret.txt")
            raised = False
        except ValueError:
            raised = True
        assert raised
