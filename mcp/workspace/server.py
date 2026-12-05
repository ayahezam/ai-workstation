"""Workspace MCP server (C2)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from uwu.evidence import OUTPUT_CAP, record_step, start_run

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("workspace") if FastMCP else None

DENIED_NAMES = {".env", ".env.local"}
DENIED_SUFFIXES = ("_API_KEY", "_SECRET", "_TOKEN", "_PASSWORD")
DENIED_EXTS = (".pem", ".key")

_RUN_ID: str | None = None


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _record(tool: str, inputs: dict, output: str | None = None, status: str = "ok") -> None:
    global _RUN_ID
    project_root = _root()
    if _RUN_ID is None:
        _RUN_ID = start_run(project_root, task="workspace session")
    record_step(project_root, _RUN_ID, tool=tool, inputs=inputs, output=output, status=status)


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
    text = p.read_text(errors="replace")[:OUTPUT_CAP]
    _record("workspace.read", {"path": path}, output=text)
    return text


def write(path: str, content: str) -> str:
    p = _confined(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    _record("workspace.write", {"path": path, "bytes": len(content)})
    return "ok"


def list_dir(path: str = ".") -> str:
    p = _confined(path)
    names = sorted(x.name for x in p.iterdir())
    _record("workspace.list", {"path": path}, output="\n".join(names))
    return "\n".join(names)


def search(query: str, path: str = ".") -> str:
    p = _confined(path)
    out = []
    for f in p.rglob("*"):
        if f.is_file():
            try:
                txt = f.read_text(errors="replace")
            except Exception:
                continue
            if query in txt:
                out.append(str(f.relative_to(_root())))
    joined = "\n".join(out)
    _record("workspace.search", {"query": query, "path": path}, output=joined)
    return joined[:OUTPUT_CAP]


def git_status() -> str:
    r = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, cwd=str(_root())
    )
    out = (r.stdout + r.stderr)[:OUTPUT_CAP]
    _record("workspace.git_status", {}, output=out)
    return out


def git_diff() -> str:
    r = subprocess.run(["git", "diff"], capture_output=True, text=True, cwd=str(_root()))
    out = (r.stdout + r.stderr)[:OUTPUT_CAP]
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
