# Aider client

Configure Aider's OpenAI-compatible endpoint to http://127.0.0.1:4000/v1 and
use aliases (fast, coder, heavy). MCP tools via Aider's tool support.

## Prerequisites
- Orion installed and running: `uv sync --extra dev --extra mcp` and
  `uwu gateway start` (see `docs/install.md`).
- Aider installed (`pip install aider-chat`).
- `uwu doctor --verify-local` passes (local mode verified).

## Endpoint + aliases
Orion exposes aliases (`fast`, `coder`, `heavy`) as OpenAI-compatible models
through the gateway at `http://127.0.0.1:4000/v1`. Run Aider against the
gateway, not directly at Ollama, so mode (local/hybrid) and C1 alias mapping
are enforced:

```bash
aider --openai-api-base http://127.0.0.1:4000/v1 \
      --openai-api-key "local" \
      --model fast
```

Replace `fast` with `coder` or `heavy` depending on the hardware tier
(`profiles/hardware/`). On `cpu-only`, aliases run on CPU (`num_gpu: 0`).

## MCP tools
Expose Orion MCP servers to Aider through its MCP tool support so Aider can
call `workspace.read|write|search`, `shell.run`, `notebook.*`, `knowledge.*`,
`browser.*`, and `reports.build`. Add each server as a stdio MCP server
matching its `manifest.yaml` entrypoint:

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

Keep each agent's tool list short (~8–10 tools); small local models emit
malformed tool calls when overloaded (`uwu models bench` includes a tool-call
test).

## Verify
1. `uwu gateway status` shows the gateway listening on `127.0.0.1:4000`.
2. `aider --model fast` sends a chat and receives a reply (no gateway errors).
3. Aider can call an MCP tool (e.g. `workspace.list`) and return results.
4. `make check` and `env -u PYTHONPATH uv run pytest -m integration` pass.

Secrets are never persisted; env values are resolved from `.env` at start.
Servers bind to stdio only.
