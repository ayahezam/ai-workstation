"""Reports MCP server tests.

Unit tests exercise manifest validation, rejection rules, and report building
with mocked filesystem. Integration test runs the full G4 task and generates
PDF + DOCX (marked integration, requires Playwright/Chromium).
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

try:
    from PIL import Image

    _PIL_AVAILABLE = True
except Exception:
    _PIL_AVAILABLE = False

from uwu.evidence import (
    add_claim,
    record_screenshot,
    start_run,
)


def _create_valid_png(path: Path) -> None:
    """Create a minimal valid PNG file for testing."""
    if _PIL_AVAILABLE:
        img = Image.new("RGB", (100, 100), color="red")
        img.save(path, "PNG")
    else:
        # Fallback: write a minimal valid PNG manually
        # PNG signature + IHDR (100x100, 8-bit RGB) + IDAT (empty) + IEND
        png_data = (
            b"\x89PNG\r\n\x1a\n"  # PNG signature
            b"\x00\x00\x00\r"  # IHDR chunk length (13)
            b"IHDR"  # IHDR chunk type
            b"\x00\x00\x00d\x00\x00\x00d\x08\x02\x00\x00\x00"  # 100x100, 8-bit, RGB
            b"\xfc\x18\xed\xa3"  # IHDR CRC
            b"\x00\x00\x00\x0c"  # IDAT chunk length (12)
            b"IDAT"  # IDAT chunk type
            b"\x08\xd7c\xf8\xff\xff\x03\x00\x01\x01\x01"  # compressed empty image data
            b"\x00\x00\x00\x00"  # IEND chunk length (0)
            b"IEND"  # IEND chunk type
            b"\xaeB`\x82"  # IEND CRC
        )
        path.write_bytes(png_data)


def _load_server_module():
    import mcp.reports.server as rs

    return rs


def _set_root(rs, d):
    os.environ["UWU_WORKSPACE_ROOT"] = d
    rs._RUN_ID = None


class TestManifestValidation:
    """Test manifest validation logic."""

    def test_valid_manifest_passes(self):
        """A complete manifest with claims + evidence + verified screenshots passes."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            # Create a run with valid manifest
            run_id = start_run(root, task="test task")
            run_dir = root / "runs" / run_id
            screenshots_dir = run_dir / "screenshots"
            screenshots_dir.mkdir(exist_ok=True)

            # Create dummy screenshot files
            s1 = screenshots_dir / "shot1.png"
            s1.write_bytes(b"fake png")

            record_screenshot(
                root,
                run_id,
                file=f"runs/{run_id}/screenshots/shot1.png",
                caption="Test screenshot",
                verified=True,
            )
            add_claim(
                root,
                run_id,
                "The page loaded correctly",
                evidence=[f"runs/{run_id}/screenshots/shot1.png"],
            )

            manifest = _load_server_module()._load_manifest(run_id)
            errors = _load_server_module()._validate_run(manifest)
            assert errors == [], errors

    def test_claim_without_evidence_rejected(self):
        """A claim with no evidence paths is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            # Add a claim without evidence directly to manifest
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["claims"] = [{"text": "Something happened", "evidence": []}]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("no evidence" in e for e in errors), errors

    def test_claim_with_missing_evidence_file_rejected(self):
        """A claim referencing a non-existent evidence file is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["claims"] = [
                {"text": "Something happened", "evidence": ["runs/nonexistent/file.png"]}
            ]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("evidence not found" in e for e in errors), errors

    def test_screenshot_without_caption_rejected(self):
        """A screenshot step without caption is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["steps"] = [
                {"n": 1, "type": "screenshot", "file": "runs/shot.png", "verified": True}
            ]  # no caption
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("missing caption" in e for e in errors), errors

    def test_screenshot_not_verified_rejected(self):
        """A screenshot step with verified=False is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["steps"] = [
                {
                    "n": 1,
                    "type": "screenshot",
                    "file": "runs/shot.png",
                    "caption": "A shot",
                    "verified": False,
                }
            ]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("not verified" in e for e in errors), errors


class TestPathConfinement:
    """Test path confinement: traversal and symlink escape are rejected."""

    def test_run_id_with_traversal_rejected(self):
        """run_id containing '..' is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)

            with pytest.raises(ValueError, match="path separators"):
                rs.build("../etc/passwd", "pdf")

    def test_run_id_with_slash_rejected(self):
        """run_id containing '/' is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)

            with pytest.raises(ValueError, match="path separators"):
                rs.build("subdir/run", "pdf")

    def test_claim_evidence_traversal_rejected(self):
        """Claim evidence with '..' traversal is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["claims"] = [{"text": "Escape attempt", "evidence": ["../../../etc/passwd"]}]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("escapes runs dir" in e for e in errors), errors

    def test_screenshot_file_traversal_rejected(self):
        """Screenshot file with '..' traversal is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["steps"] = [
                {
                    "n": 1,
                    "type": "screenshot",
                    "file": "../../etc/passwd",
                    "caption": "Escape",
                    "verified": True,
                }
            ]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("escapes runs dir" in e for e in errors), errors

    def test_screenshot_not_under_screenshots_rejected(self):
        """Screenshot file outside screenshots/ dir is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            # Put screenshot under logs/ instead of screenshots/
            manifest["steps"] = [
                {
                    "n": 1,
                    "type": "screenshot",
                    "file": f"runs/{run_id}/logs/shot.png",
                    "caption": "Wrong dir",
                    "verified": True,
                }
            ]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            assert any("not under runs/<run_id>/screenshots" in e for e in errors), errors

    def test_symlink_escape_rejected(self):
        """Symlink pointing outside runs dir is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task")
            run_dir = root / "runs" / run_id
            screenshots_dir = run_dir / "screenshots"
            screenshots_dir.mkdir(exist_ok=True)

            # Create a file outside the run dir
            outside = root / "secret.txt"
            outside.write_text("secret data")

            # Create a symlink inside screenshots/ pointing outside
            symlink = screenshots_dir / "escape.png"
            symlink.symlink_to(outside)

            manifest_path = root / "runs" / run_id / "manifest.yaml"
            manifest = yaml.safe_load(manifest_path.read_text())
            manifest["steps"] = [
                {
                    "n": 1,
                    "type": "screenshot",
                    "file": f"runs/{run_id}/screenshots/escape.png",
                    "caption": "Symlink escape",
                    "verified": True,
                }
            ]
            manifest_path.write_text(yaml.safe_dump(manifest))

            manifest = rs._load_manifest(run_id)
            errors = rs._validate_run(manifest)
            # The symlink target is outside runs dir, so _confined_path should reject it
            assert any("escapes runs dir" in e for e in errors), errors


class TestReportBuilding:
    """Test PDF and DOCX report generation."""

    def test_build_pdf(self):
        """Building a PDF from a valid manifest succeeds."""
        rs = _load_server_module()
        if not rs._REPORTLAB_AVAILABLE:
            pytest.skip("reportlab not installed")

        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task", models_used=["mock-model"])
            run_dir = root / "runs" / run_id
            screenshots_dir = run_dir / "screenshots"
            screenshots_dir.mkdir(exist_ok=True)

            s1 = screenshots_dir / "shot1.png"
            _create_valid_png(s1)
            # minimal PNG header

            record_screenshot(
                root,
                run_id,
                file=f"runs/{run_id}/screenshots/shot1.png",
                caption="Test screenshot",
                verified=True,
            )
            add_claim(
                root, run_id, "The page loaded", evidence=[f"runs/{run_id}/screenshots/shot1.png"]
            )

            output_path = rs.build(run_id, "pdf")
            assert (root / output_path).exists()
            assert output_path.endswith(".pdf")
            assert (root / output_path).stat().st_size > 0

    def test_build_docx(self):
        """Building a DOCX from a valid manifest succeeds."""
        rs = _load_server_module()
        if not rs._DOCX_AVAILABLE:
            pytest.skip("python-docx not installed")

        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)

            run_id = start_run(root, task="test task", models_used=["mock-model"])
            run_dir = root / "runs" / run_id
            screenshots_dir = run_dir / "screenshots"
            screenshots_dir.mkdir(exist_ok=True)

            s1 = screenshots_dir / "shot1.png"
            _create_valid_png(s1)

            record_screenshot(
                root,
                run_id,
                file=f"runs/{run_id}/screenshots/shot1.png",
                caption="Test screenshot",
                verified=True,
            )
            add_claim(
                root, run_id, "The page loaded", evidence=[f"runs/{run_id}/screenshots/shot1.png"]
            )

            output_path = rs.build(run_id, "docx")
            assert (root / output_path).exists()
            assert output_path.endswith(".docx")
            assert (root / output_path).stat().st_size > 0

    def test_build_invalid_format_rejected(self):
        """Building with an unknown format is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)
            root = Path(d)
            run_id = start_run(root, task="test task")

            with pytest.raises(ValueError, match="format must be 'pdf' or 'docx'"):
                rs.build(run_id, "txt")

    def test_build_nonexistent_run_rejected(self):
        """Building for a non-existent run ID is rejected."""
        rs = _load_server_module()
        with tempfile.TemporaryDirectory() as d:
            _set_root(rs, d)

            with pytest.raises(ValueError, match="manifest not found"):
                rs.build("nonexistent", "pdf")


class TestManifestSchema:
    """Test that the server manifest validates against schemas/manifest-1.json."""

    def test_server_manifest_schema_valid(self):
        """The reports server manifest validates against schemas/manifest-1.json."""
        import jsonschema

        repo_root = Path(__file__).resolve().parents[1]
        schema = json.loads((repo_root / "schemas" / "manifest-1.json").read_text())
        manifest = yaml.safe_load((repo_root / "mcp" / "reports" / "manifest.yaml").read_text())
        errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(manifest)]
        assert errors == [], errors


@pytest.mark.integration
def test_g4_end_to_end_report_generation(monkeypatch):
    """Integration test: run G4 task and generate PDF + DOCX reports.

    Requires Playwright and Chromium. Skips if not available.
    """
    rs = _load_server_module()
    if not hasattr(rs, "_REPORTLAB_AVAILABLE") or not rs._REPORTLAB_AVAILABLE:
        pytest.skip("reportlab not installed")
    if not hasattr(rs, "_DOCX_AVAILABLE") or not rs._DOCX_AVAILABLE:
        pytest.skip("python-docx not installed")

    import mcp.browser.server as bs

    if not bs._PLAYWRIGHT_AVAILABLE:
        pytest.skip("playwright not installed")

    import socket
    import subprocess
    import sys
    import time

    repo_root = Path(__file__).resolve().parents[1]
    serve_script = repo_root / "evals" / "golden" / "g4" / "site" / "serve.py"

    def find_free_port():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    port = find_free_port()
    proc = subprocess.Popen(
        [sys.executable, str(serve_script), str(port)],
        cwd=str(repo_root),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 15
        connected = False
        while time.time() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    connected = True
                    break
            except OSError:
                time.sleep(0.2)
        if not connected:
            pytest.skip("G4 test site did not start")

        url = f"http://127.0.0.1:{port}/"
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost,127.0.0.1")
        monkeypatch.setenv("UWU_WORKSPACE_ROOT", str(repo_root))
        bs._RUN_ID = None
        bs._SESSIONS.clear()

        # Run the G4 task steps
        msg = bs.open(url)
        assert "accessibility snapshot captured" in msg
        sid = next(iter(bs._SESSIONS.keys()))

        bs.snapshot(sid)
        bs.screenshot(sid, file="g4/screenshot-1.png")
        bs.type(sid, "#name", "Ada Lovelace")
        bs.type(sid, "#email", "ada@example.com")
        bs.type(sid, "#message", "Hello from Orion")
        bs.screenshot(sid, file="g4/screenshot-2.png")
        bs.click(sid, "#submit")
        bs.screenshot(sid, file="g4/screenshot-3.png")
        bs.close(sid)

        run_id = bs._RUN_ID
        assert run_id is not None

        # Build reports
        pdf_path = rs.build(run_id, "pdf")
        docx_path = rs.build(run_id, "docx")

        # Verify outputs exist in evals/results/
        assert (repo_root / pdf_path).exists(), f"PDF not found: {pdf_path}"
        assert (repo_root / docx_path).exists(), f"DOCX not found: {docx_path}"
        assert (repo_root / pdf_path).stat().st_size > 0
        assert (repo_root / docx_path).stat().st_size > 0

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
