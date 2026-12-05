"""Workspace MCP server (C2)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from uwu.evidence import cap_output, record_step, start_run

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("workspace") if FastMCP else None

DENIED_NAMES = {".env", ".env.local"}
DENIED_SUFFIXES = ("_API_KEY", "_SECRET", "_TOKEN", "_PASSWORD")
DENIED_EXTS = (".pem", ".key")

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*\S{8,}"),
]

_RUN_ID: str | None = None


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _run_dir() -> Path:
    global _RUN_ID
    root = _root()
    if _RUN_ID is None or not (root / "runs" / _RUN_ID).exists():
        _RUN_ID = start_run(root, task="workspace session")
    return root / "runs" / _RUN_ID


def _record(tool: str, inputs: dict, output: str | None = None, status: str = "ok") -> None:
    record_step(_root(), _run_dir().name, tool=tool, inputs=inputs, output=output, status=status)


def _has_secret(text: str) -> bool:
    return any(p.search(text) for p in SECRET_PATTERNS)


def _confined(rel: str) -> Path:
    root = _root()
    target = (root / rel).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise ValueError("path escapes workspace root") from None
    if target.exists():
        real = target.resolve()
        try:
            real.relative_to(root)
        except ValueError:
            raise ValueError("symlink escapes workspace root") from None
    name = target.name
    if name in DENIED_NAMES or name.endswith(DENIED_SUFFIXES) or name.endswith(DENIED_EXTS):
        raise ValueError(f"denied filename: {name}") from None
    return target


def read(path: str) -> str:
    p = _confined(path)
    text = p.read_text(errors="replace")
    if _has_secret(text):
        raise ValueError(f"secret content denied: {path}")
    out = cap_output(text, run_dir=_run_dir(), name=f"read-{p.name}")
    _record("workspace.read", {"path": path}, output=out)
    return out


def write(path: str, content: str) -> str:
    p = _confined(path)
    if _has_secret(content):
        raise ValueError("refusing to write secret content")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    _record("workspace.write", {"path": path, "bytes": len(content.encode("utf-8"))})
    return "ok"


def list_dir(path: str = ".") -> str:
    p = _confined(path)
    names = sorted(x.name for x in p.iterdir())
    out = cap_output("\n".join(names), run_dir=_run_dir(), name="list")
    _record("workspace.list", {"path": path}, output=out)
    return out


def search(query: str, path: str = ".") -> str:
    p = _confined(path)
    out = []
    for f in p.rglob("*"):
        if f.is_file():
            try:
                txt = f.read_text(errors="replace")
            except Exception:
                continue
            if _has_secret(txt):
                continue
            if query in txt:
                out.append(str(f.relative_to(_root())))
    capped = cap_output("\n".join(out), run_dir=_run_dir(), name="search")
    _record("workspace.search", {"query": query, "path": path}, output=capped)
    return capped


def git_status() -> str:
    r = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, cwd=str(_root())
    )
    out = cap_output(r.stdout + r.stderr, run_dir=_run_dir(), name="git-status")
    _record("workspace.git_status", {}, output=out)
    return out


def git_diff() -> str:
    r = subprocess.run(["git", "diff"], capture_output=True, text=True, cwd=str(_root()))
    out = cap_output(r.stdout + r.stderr, run_dir=_run_dir(), name="git-diff")
    _record("workspace.git_diff", {}, output=out)
    return out


if mcp is not None:
    mcp.tool()(read)
    mcp.tool()(write)
    mcp.tool(name="list")(list_dir)
    mcp.tool()(search)
    mcp.tool(name="git_status")(git_status)
    mcp.tool(name="git_diff")(git_diff)


if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
