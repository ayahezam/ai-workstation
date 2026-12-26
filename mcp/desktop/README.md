# Desktop MCP Server (stub — M9 design only)

No implementation yet. See `docs/design/desktop-gui.md` for the planned
desktop wrapper around MCP servers + gateway.

## Manifest

`mcp/desktop/manifest.yaml` declares a stdio server named `desktop` with no
tools (tier T0, output cap 8 KB). It registers nothing and starts nothing, so
it is safe to list in an MCP client config without side effects.

```json
{
  "mcpServers": {
    "desktop": { "command": "python", "args": ["-m", "mcp.desktop.server"] }
  }
}
```

## Status

Stub only. No desktop/GUI automation is implemented in v0.1.
