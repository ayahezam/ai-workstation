"""Desktop MCP server stub (M9 — design only, no implementation).

Future: desktop wrapper around MCP servers + gateway (see
docs/design/desktop-gui.md). This stub registers no tools and does nothing
when started, so it is safe to list in an MCP config without side effects.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("desktop") if FastMCP else None

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
