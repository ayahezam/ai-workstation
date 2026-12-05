# Kilo client

Configure Kilo to use Orion MCP servers over stdio. Each server's `manifest.yaml` declares tools and output cap (8 KB default).

## Servers

- `mcp/workspace` — workspace.read|write|list|search|git_status|git_diff
- `mcp/shell` — shell.run (runs in sandbox container)

## Example (kilo.json)

```json
{
  "mcpServers": {
    "workspace": { "command": "python", "args": ["-m", "mcp.workspace.server"] },
    "shell": { "command": "python", "args": ["-m", "mcp.shell.server"] }
  }
}
```

Secrets are never persisted; env values resolved from `.env` at start. Servers bind to stdio only.