"""Shell MCP server (C2)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uwu.sandbox import run_sandbox

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("shell") if FastMCP else None


def run(command: str, lang: str = "bash") -> str:
    code = command
    rc, out, err = run_sandbox(code, lang=lang)
    combined = f"exit={rc}\nstdout:\n{out}\nstderr:\n{err}"
    return combined[:8192]


if mcp is not None:
    mcp.tool(name="run")(run)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
