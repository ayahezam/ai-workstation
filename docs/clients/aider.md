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
      --model openai/fast
```

Replace `openai/fast` with `openai/coder` or `openai/heavy` depending on the
hardware tier (`profiles/hardware/`). On `cpu-only`, aliases run on CPU
(`num_gpu: 0`).

## MCP tools
Expose Orion MCP servers to Aider via Aider's `--mcp` flag (one per server)
so Aider can call `workspace.read|write|search`, `shell.run`, `notebook.*`,
`knowledge.*`, `browser.*`, and `reports.build`. Each server is a stdio MCP
server matching its `manifest.yaml` entrypoint:

```bash
aider --model openai/fast \
  --mcp "python -m mcp.workspace.server" \
  --mcp "python -m mcp.shell.server" \
  --mcp "python -m mcp.notebook.server" \
  --mcp "python -m mcp.knowledge.server" \
  --mcp "python -m mcp.browser.server" \
  --mcp "python -m mcp.reports.server"
```

Keep each agent's tool list short (~8–10 tools); small local models emit
malformed tool calls when overloaded (`uv run uwu models bench` includes a
tool-call test).

## Verify
1. `uv run uwu gateway status` shows the gateway listening on `127.0.0.1:4000`.
2. `aider --model openai/fast` sends a chat and receives a reply (no gateway errors).
3. Aider can call an MCP tool (e.g. `workspace.list`) and return results.
4. `make check` and `env -u PYTHONPATH uv run pytest -m integration` pass.

Secrets are never persisted; env values are resolved from `.env` at start.
Servers bind to stdio only.
