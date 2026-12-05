import os
import tempfile
from pathlib import Path

import pytest
from src.uwu.sandbox import OUTPUT_CAP, truncate_output

from uwu.evidence import (
    cap_output,
    load_evidence_schema,
    record_step,
    start_run,
    validate_manifest,
)


def test_truncate_output():
    big = "a" * (OUTPUT_CAP + 100)
    out = truncate_output(big)
    assert len(out) <= OUTPUT_CAP
    assert "truncated" in out


def test_cap_output_saves_full_log(tmp_path):
    big = "b" * (OUTPUT_CAP + 500)
    out = cap_output(big, run_dir=tmp_path, name="stdout")
    log = tmp_path / "logs" / "stdout.log"
    assert log.exists()
    assert log.read_text() == big
    assert str(log) in out
    assert len(out) <= OUTPUT_CAP


def _set_root(d: str) -> None:
    os.environ["UWU_WORKSPACE_ROOT"] = d


def test_denied_filenames():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        for name in [
            ".env",
            ".env.local",
            "foo_API_KEY",
            "x_SECRET",
            "t_TOKEN",
            "p_PASSWORD",
            "id.key",
            "server.pem",
        ]:
            with pytest.raises(ValueError):
                _confined(name)


def test_path_traversal():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        with pytest.raises(ValueError):
            _confined("../etc/passwd")


def test_symlink_escape():
    from mcp.workspace.server import _confined

    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        outside = Path(tempfile.mkdtemp())
        (root / "link").symlink_to(outside)
        _set_root(str(root))
        with pytest.raises(ValueError):
            _confined("link/secret.txt")


def test_workspace_tool_behavior():
    from mcp.workspace.server import list_dir, read, search, write

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        assert write("a.txt", "hello") == "ok"
        assert read("a.txt") == "hello"
        assert "a.txt" in list_dir()
        assert "a.txt" in search("hello")


def test_secret_content_read_denied():
    from mcp.workspace.server import read

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        Path(d, "k.txt").write_text("-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n")
        with pytest.raises(ValueError):
            read("k.txt")


def test_secret_content_write_denied():
    from mcp.workspace.server import write

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        with pytest.raises(ValueError):
            write("leak.txt", "AKIA" + "1234567890ABCDEF")


def test_search_skips_secret_files():
    from mcp.workspace.server import search, write

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        write("good.txt", "hello world")
        Path(d, "bad.txt").write_text("token = " + "z" * 20 + " hello")
        results = search("hello")
        assert "good.txt" in results
        assert "bad.txt" not in results


@pytest.mark.integration
def test_shell_tool_behavior():
    from mcp.shell.server import run

    out = run("echo hi")
    assert "exit=0" in out
    assert "hi" in out


def test_evidence_matches_schema():
    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="schema test")
        record_step(
            project_root,
            run_id,
            tool="workspace.read",
            inputs={"path": "a.txt"},
            output="file-data",
        )
        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []
