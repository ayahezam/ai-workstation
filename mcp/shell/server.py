"""Shell MCP server (C2)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uwu.evidence import cap_output, record_step, start_run
from uwu.sandbox import run_sandbox

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("shell") if FastMCP else None


def run(command: str, lang: str = "bash") -> str:
    project_root = Path.cwd()
    run_id = start_run(project_root, task=f"shell: {command}")
    rc, out, err = run_sandbox(command, lang=lang, project_root=project_root, run_id=run_id)
    record_step(
        project_root,
        run_id,
        tool="shell.run",
        inputs={"command": command, "lang": lang},
        output=f"exit={rc}\nstdout:\n{out}\nstderr:\n{err}",
        status="ok" if rc == 0 else "error",
    )
    combined = f"exit={rc}\nstdout:\n{out}\nstderr:\n{err}"
    return cap_output(combined, run_dir=project_root / "runs" / run_id, name="shell")


if mcp is not None:
    mcp.tool(name="run")(run)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
