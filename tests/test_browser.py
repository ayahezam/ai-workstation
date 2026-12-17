"""Browser MCP server tests.

Unit tests exercise the allowlist, session lifecycle and evidence recording
without a real browser (Playwright is mocked). The integration test runs a
real headless Chromium against the G4 test site and skips when Playwright/
Chromium is not installed.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

from uwu.evidence import load_evidence_schema, validate_manifest


def _load_server_module():
    import mcp.browser.server as bs

    return bs


def _set_root(bs, d):
    os.environ["UWU_WORKSPACE_ROOT"] = d
    bs._RUN_ID = None
    bs._SESSIONS.clear()


class FakePage:
    def __init__(self):
        self.title_value = "Orion Browser Test Site"
        self.aria = (
            "<role>rootWebArea</role>"
            "<role>heading name='Contact Us'/>"
            "<role>form name='contact-form'/>"
        )
        self.clicked = []
        self.filled = []
        self.screenshot_path = None

    def title(self):
        return self.title_value

    def aria_snapshot(self):
        return self.aria

    def click(self, selector, timeout=None):
        self.clicked.append(selector)

    def fill(self, selector, text, timeout=None):
        self.filled.append((selector, text))

    def screenshot(self, path=None, full_page=True):
        self.screenshot_path = str(path)
        if path is not None:
            Path(path).touch()


class FakeSession:
    def __init__(self, session_id, url):
        self.session_id = session_id
        self.url = url
        self.page = FakePage()
        self._a11y = None
        self.closed = False

    def title(self):
        return self.page.title()

    def snapshot(self):
        if self._a11y is None:
            self._a11y = self.page.aria_snapshot()
        return self._a11y

    def click(self, selector):
        self.page.click(selector)
        return f"clicked {selector}"

    def type_text(self, selector, text):
        self.page.fill(selector, text)
        return f"typed into {selector}"

    def screenshot(self, path):
        self.page.screenshot(path)
        return str(path)

    def close(self):
        self.closed = True


@pytest.fixture
def mock_browser(monkeypatch):
    bs = _load_server_module()
    monkeypatch.setattr(bs, "_BrowserSession", FakeSession)
    monkeypatch.setattr(bs, "_PLAYWRIGHT_AVAILABLE", True)
    bs._SESSIONS.clear()
    yield
    bs._SESSIONS.clear()


def test_validate_url_allowed(monkeypatch):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost,127.0.0.1")
        assert bs._validate_url("http://localhost:8976/") == "http://localhost:8976/"
        assert bs._validate_url("https://127.0.0.1/path") == "https://127.0.0.1/path"


def test_validate_url_rejects_non_http(monkeypatch):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost")
        with pytest.raises(ValueError, match="only http/https"):
            bs._validate_url("ftp://localhost/x")


def test_validate_url_rejects_disallowed_domain(monkeypatch):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost,127.0.0.1")
        with pytest.raises(ValueError, match="domain not in allowlist"):
            bs._validate_url("http://evil.example.com/")


def test_validate_url_rejects_no_host(monkeypatch):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost")
        with pytest.raises(ValueError, match="no host"):
            bs._validate_url("http:///")


def test_open_snapshot_click_type_screenshot_close(monkeypatch, mock_browser):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost,127.0.0.1")

        msg = bs.open("http://localhost:8976/")
        assert "opened http://localhost:8976/" in msg
        assert "accessibility snapshot captured" in msg
        assert "session=" in msg

        sid = next(iter(bs._SESSIONS.keys()))
        assert bs._SESSIONS[sid].url == "http://localhost:8976/"

        snap = bs.snapshot(sid)
        assert "rootWebArea" in snap

        click = bs.click(sid, "#submit")
        assert "clicked #submit" in click
        assert bs._SESSIONS[sid].page.clicked == ["#submit"]

        typ = bs.type(sid, "#name", "Ada")
        assert "typed into #name" in typ
        assert bs._SESSIONS[sid].page.filled == [("#name", "Ada")]

        scr = bs.screenshot(sid)
        assert "screenshot saved" in scr

        session = bs._SESSIONS[sid]
        close = bs.close(sid)
        assert "closed session" in close
        assert session.closed is True
        assert sid not in bs._SESSIONS


def test_unknown_session_rejected(monkeypatch, mock_browser):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost")
        with pytest.raises(ValueError, match="unknown browser session"):
            bs.click("nope", "#x")


def test_evidence_manifest_valid(monkeypatch, mock_browser):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost,127.0.0.1")

        bs.open("http://localhost:8976/")
        sid = next(iter(bs._SESSIONS.keys()))
        bs.screenshot(sid)
        bs.close(sid)

        run_id = bs._RUN_ID
        assert run_id is not None
        errors = validate_manifest(Path(d), run_id, load_evidence_schema())
        assert errors == []
        manifest = yaml.safe_load((Path(d) / "runs" / run_id / "manifest.yaml").read_text())
        screenshot_steps = [step for step in manifest["steps"] if step["type"] == "screenshot"]
        assert len(screenshot_steps) == 1
        assert screenshot_steps[0]["verified"] is True


def test_screenshot_rejects_path_escape(monkeypatch, mock_browser):
    bs = _load_server_module()
    with tempfile.TemporaryDirectory() as d:
        _set_root(bs, d)
        monkeypatch.setenv("UWU_BROWSER_ALLOWED_DOMAINS", "localhost")
        bs.open("http://localhost:8976/")
        sid = next(iter(bs._SESSIONS.keys()))
        with pytest.raises(ValueError, match="escapes"):
            bs.screenshot(sid, file="../outside.png")
        bs.close(sid)


def test_manifest_schema_valid():
    """The server manifest validates against schemas/manifest-1.json."""
    import yaml
    from jsonschema import Draft202012Validator

    repo_root = Path(__file__).resolve().parents[1]
    schema = json.loads((repo_root / "schemas" / "manifest-1.json").read_text())
    manifest = yaml.safe_load((repo_root / "mcp" / "browser" / "manifest.yaml").read_text())
    errors = [e.message for e in Draft202012Validator(schema).iter_errors(manifest)]
    assert errors == [], errors


@pytest.mark.integration
def test_g4_end_to_end(monkeypatch):
    """Real headless Chromium against the G4 test site.

    Skips when Playwright or Chromium is not installed.
    """
    bs = _load_server_module()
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
        # Wait for the site to accept connections.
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

        # 1. open -> session + accessibility snapshot
        msg = bs.open(url)
        assert "accessibility snapshot captured" in msg
        sid = next(iter(bs._SESSIONS.keys()))

        # 2. snapshot
        snap = bs.snapshot(sid)
        assert "Contact Us" in snap

        # 3. screenshot 1 (empty form)
        s1 = bs.screenshot(sid, file="g4/screenshot-1.png")
        assert "screenshot saved" in s1

        # 4. type + 5. screenshot 2 (filled form)
        bs.type(sid, "#name", "Ada Lovelace")
        bs.type(sid, "#email", "ada@example.com")
        bs.type(sid, "#message", "Hello from Orion")
        s2 = bs.screenshot(sid, file="g4/screenshot-2.png")
        assert "screenshot saved" in s2

        # 6. click submit + 7. screenshot 3 (confirmation)
        bs.click(sid, "#submit")
        confirmation = bs.snapshot(sid)
        assert "Thank you! Your message was received." in confirmation
        s3 = bs.screenshot(sid, file="g4/screenshot-3.png")
        assert "screenshot saved" in s3

        # 8. close
        close = bs.close(sid)
        assert "closed session" in close

        # All three screenshots exist on disk.
        runs_root = repo_root / "runs"
        for rel in ["g4/screenshot-1.png", "g4/screenshot-2.png", "g4/screenshot-3.png"]:
            assert (runs_root / bs._RUN_ID / "screenshots" / rel).exists(), rel

        # All three screenshot evidence steps are verified in the manifest.
        manifest_path = runs_root / bs._RUN_ID / "manifest.yaml"
        manifest = yaml.safe_load(manifest_path.read_text())
        screenshot_steps = [step for step in manifest["steps"] if step["type"] == "screenshot"]
        assert len(screenshot_steps) == 3, screenshot_steps
        for step in screenshot_steps:
            assert step["verified"] is True, step
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
