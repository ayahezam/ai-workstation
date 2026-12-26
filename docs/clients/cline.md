# Cline client

Point Cline at Orion MCP servers over stdio (same commands as kilo.md). Use
aliases only via the gateway at http://127.0.0.1:4000/v1.

## Prerequisites
- Orion installed and running: `uv sync --extra dev --extra mcp` and
  `uv run uwu gateway start` (see `docs/install.md`).
- Cline installed in VS Code / your editor.
- `uv run uwu doctor --verify-local` passes (local mode verified).

## Servers
Add Orion's MCP servers to Cline's MCP settings (stdio). Each server's
`manifest.yaml` declares tools and output cap (8 KB default):

| Server | Tools |
|--------|-------|
| `mcp/workspace` | workspace.read|write|list|search|git_status|git_diff |
| `mcp/shell` | shell.run (sandbox container) |
| `mcp/notebook` | notebook.list_cells|read_cell|edit_cell|run_cell|run_all|get_outputs |
| `mcp/knowledge` | knowledge.index_path|search|repo_map|get_chunk |
| `mcp/browser` | browser.open|snapshot|click|type|screenshot|close |
| `mcp/reports` | reports.build (PDF/DOCX from manifest) |

## Example (Cline MCP settings)

```json
{
  "mcpServers": {
    "workspace": { "command": "python", "args": ["-m", "mcp.workspace.server"] },
    "shell": { "command": "python", "args": ["-m", "mcp.shell.server"] },
    "notebook": { "command": "python", "args": ["-m", "mcp.notebook.server"] },
    "knowledge": { "command": "python", "args": ["-m", "mcp.knowledge.server"] },
    "browser": { "command": "python", "args": ["-m", "mcp.browser.server"] },
    "reports": { "command": "python", "args": ["-m", "mcp.reports.server"] }
  }
}
```

## Aliases via gateway
Orion exposes aliases (`fast`, `coder`, `heavy`) as OpenAI-compatible models
through the gateway at `http://127.0.0.1:4000/v1`. In Cline, add the gateway
as an OpenAI-compatible model and pick an alias by name. Do not point Cline
directly at Ollama; route through the gateway so mode (local/hybrid) and C1
alias mapping are enforced.

## Verify
1. `uv run uwu gateway status` shows the gateway listening on `127.0.0.1:4000`.
2. Cline connects to each stdio server without "failed to start" errors.
3. A Cline chat using alias `fast` can run `workspace.list` and `shell.run`
   and returns results.
4. `make check` and `env -u PYTHONPATH uv run pytest -m integration` pass.

Secrets are never persisted; env values are resolved from `.env` at start.
Servers bind to stdio only.
