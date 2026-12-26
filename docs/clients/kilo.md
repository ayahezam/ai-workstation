# Kilo client

Configure Kilo to use Orion MCP servers over stdio. Each server's `manifest.yaml` declares tools and output cap (8 KB default).

## Servers

- `mcp/workspace` — workspace.read|write|list|search|git_status|git_diff
- `mcp/shell` — shell.run (runs in sandbox container)
- `mcp/notebook` — notebook.list_cells|read_cell|edit_cell|run_cell|run_all|get_outputs (kernel in sandbox)
- `mcp/knowledge` — knowledge.index_path|search|repo_map|get_chunk (local embeddings, SQLite)
- `mcp/browser` — browser.open|snapshot|click|type|screenshot|close (headless Playwright, domain allowlist)
- `mcp/reports` — reports.build (PDF/DOCX from manifest)

## Example (kilo.json)

```json
{
  "mcpServers": {
    "workspace": { "command": "python", "args": ["-m", "mcp.workspace.server"] },
    "shell": { "command": "python", "args": ["-m", "mcp.shell.server"] },
    "notebook": { "command": "python", "args": ["-m", "mcp.notebook.server"] },
    "knowledge": { "command": "python", "args": ["-m", "mcp.knowledge.server"] }
  }
}
```

Secrets are never persisted; env values resolved from `.env` at start. Servers bind to stdio only.