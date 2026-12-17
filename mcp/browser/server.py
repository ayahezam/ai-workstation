"""Browser MCP server (C2).

Playwright-driven browser automation. Runs headless by default (Wayland-safe,
never touches the host desktop). Each session uses a fresh, throwaway browser
context (incognito, no persistent profile). Navigation is restricted to a
domain allowlist. Accessibility snapshots are captured on every ``open`` and
via the ``snapshot`` tool.

Tools: open, snapshot, click, type, screenshot, close.
"""

from __future__ import annotations

import contextlib
import os
import uuid
from pathlib import Path
from urllib.parse import urlparse

from uwu.evidence import cap_output, record_screenshot, record_step, start_run

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("browser") if FastMCP else None

try:
    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]

    _PLAYWRIGHT_AVAILABLE = True
except Exception:  # pragma: no cover - playwright/browsers may not be installed
    sync_playwright = None  # type: ignore[assignment]
    _PLAYWRIGHT_AVAILABLE = False

_DEFAULT_ALLOWED_DOMAINS = "localhost,127.0.0.1"
_SESSIONS: dict[str, _BrowserSession] = {}
_RUN_ID: str | None = None


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _run_dir() -> Path:
    global _RUN_ID
    root = _root()
    if _RUN_ID is None or not (root / "runs" / _RUN_ID).exists():
        _RUN_ID = start_run(root, task="browser session")
    return root / "runs" / _RUN_ID


def _record(tool: str, inputs: dict, output: str | None = None, status: str = "ok") -> None:
    record_step(_root(), _run_dir().name, tool=tool, inputs=inputs, output=output, status=status)


def _allowed_domains() -> set[str]:
    raw = os.environ.get("UWU_BROWSER_ALLOWED_DOMAINS", _DEFAULT_ALLOWED_DOMAINS)
    return {d.strip().lower() for d in raw.split(",") if d.strip()}


def _validate_url(url: str) -> str:
    """Return the URL if allowed, otherwise raise ValueError."""
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise ValueError(f"invalid URL: {url}") from exc
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"only http/https URLs are allowed: {url}")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError(f"URL has no host: {url}")
    if host not in _allowed_domains():
        raise ValueError(f"domain not in allowlist: {host}")
    return url


class _BrowserSession:
    """A single throwaway browser session (page + context + browser)."""

    def __init__(self, session_id: str, url: str) -> None:
        if not _PLAYWRIGHT_AVAILABLE:
            raise RuntimeError("playwright is not installed")
        self.session_id = session_id
        self.url = url
        self._playwright = sync_playwright().start()
        # Headless by default: Wayland-safe, no host desktop, no Xvfb needed.
        # Set UWU_BROWSER_HEADLESS=false to run headed (requires a display,
        # e.g. Xvfb inside a container).
        headless = os.environ.get("UWU_BROWSER_HEADLESS", "true").lower() not in (
            "false",
            "0",
            "no",
        )
        self._browser = self._playwright.chromium.launch(headless=headless)
        # Throwaway profile: incognito context, no storage state persisted.
        self._context = self._browser.new_context(
            accept_downloads=False,
            ignore_https_errors=False,
        )
        self._page = self._context.new_page()
        self._page.goto(url, wait_until="domcontentloaded")
        self._a11y: str | None = None

    def title(self) -> str:
        return self._page.title()

    def snapshot(self) -> str:
        if self._a11y is None:
            self._a11y = self._page.aria_snapshot()
        return self._a11y

    def click(self, selector: str) -> str:
        self._page.click(selector, timeout=10000)
        self._a11y = None  # DOM may have changed; refresh on next snapshot
        return f"clicked {selector}"

    def type_text(self, selector: str, text: str) -> str:
        self._page.fill(selector, text, timeout=10000)
        self._a11y = None
        return f"typed into {selector}"

    def screenshot(self, path: Path) -> str:
        self._page.screenshot(path=str(path), full_page=True)
        return str(path)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._context.close()
        with contextlib.suppress(Exception):
            self._browser.close()
        with contextlib.suppress(Exception):
            self._playwright.stop()


def _require_session(session_id: str) -> _BrowserSession:
    session = _SESSIONS.get(session_id)
    if session is None:
        raise ValueError(f"unknown browser session: {session_id}")
    return session


def open(url: str) -> str:
    """Open a URL in a new throwaway browser session.

    Returns a session id plus the page title and an accessibility snapshot.
    Navigation is confined to the domain allowlist
    (``UWU_BROWSER_ALLOWED_DOMAINS``, default localhost/127.0.0.1).
    """
    _validate_url(url)
    session_id = uuid.uuid4().hex[:12]
    session = _BrowserSession(session_id, url)
    _SESSIONS[session_id] = session
    title = session.title()
    a11y = session.snapshot()
    msg = (
        f"opened {url}\nsession={session_id}\ntitle={title}\n"
        f"accessibility snapshot captured ({len(a11y)} chars)"
    )
    _record("browser.open", {"url": url, "session": session_id}, output=msg)
    return cap_output(msg, run_dir=_run_dir(), name="open")


def snapshot(session_id: str) -> str:
    """Return the accessibility snapshot of the current page."""
    session = _require_session(session_id)
    a11y = session.snapshot()
    out = a11y if a11y else "empty"
    _record("browser.snapshot", {"session": session_id}, output=out)
    return cap_output(out, run_dir=_run_dir(), name="snapshot")


def click(session_id: str, selector: str) -> str:
    """Click the element matching ``selector`` on the current page."""
    session = _require_session(session_id)
    msg = session.click(selector)
    _record("browser.click", {"session": session_id, "selector": selector}, output=msg)
    return cap_output(msg, run_dir=_run_dir(), name="click")


def type(session_id: str, selector: str, text: str) -> str:
    """Type ``text`` into the element matching ``selector``."""
    session = _require_session(session_id)
    msg = session.type_text(selector, text)
    _record(
        "browser.type",
        {"session": session_id, "selector": selector, "text": text},
        output=msg,
    )
    return cap_output(msg, run_dir=_run_dir(), name="type")


def screenshot(session_id: str, file: str | None = None) -> str:
    """Take a full-page screenshot and store it under ``runs/<id>/screenshots/``.

    Returns the screenshot path relative to the project root and records a
    verified screenshot evidence step (after the file is successfully saved).
    """
    session = _require_session(session_id)
    root = _root()
    screenshots = _run_dir() / "screenshots"
    screenshots.mkdir(parents=True, exist_ok=True)
    name = file or f"browser-{session_id}-{uuid.uuid4().hex[:8]}.png"
    if Path(name).is_absolute():
        raise ValueError("screenshot file must be relative to runs/<id>/screenshots/")
    path = (screenshots / name).resolve()
    if not path.is_relative_to(screenshots.resolve()):
        raise ValueError("screenshot file escapes runs/<id>/screenshots/")
    session.screenshot(path)
    if not path.is_file():
        raise RuntimeError("browser screenshot was not saved")
    rel = str(path.relative_to(root))
    record_screenshot(
        root,
        _run_dir().name,
        file=rel,
        caption=f"Browser session {session_id} screenshot",
        verified=True,
    )
    msg = f"screenshot saved: {rel}"
    _record("browser.screenshot", {"session": session_id, "file": rel}, output=msg)
    return cap_output(msg, run_dir=_run_dir(), name="screenshot")


def close(session_id: str) -> str:
    """Close the browser session and release its resources."""
    session = _SESSIONS.pop(session_id, None)
    if session is None:
        raise ValueError(f"unknown browser session: {session_id}")
    session.close()
    msg = f"closed session {session_id}"
    _record("browser.close", {"session": session_id}, output=msg)
    return cap_output(msg, run_dir=_run_dir(), name="close")


if mcp is not None:
    mcp.tool()(open)
    mcp.tool()(snapshot)
    mcp.tool()(click)
    mcp.tool()(type)
    mcp.tool()(screenshot)
    mcp.tool()(close)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
