# Desktop/GUI design (M9 — design only)

No implementation in v0.1.0. This document describes the planned desktop
wrapper around Orion's MCP servers + gateway. It is additive design material;
nothing here is implemented or wired.

## Purpose
A thin local desktop shell that gives a non-CLI user access to Orion's MCP
servers (workspace, shell, notebook, knowledge, browser, reports) through a
graphical interface, while keeping all execution local-first and routed through
the hardened gateway at `http://127.0.0.1:4000/v1`.

## What it wraps
The desktop app is a client, not a server. It talks to:

- **Gateway** (`http://127.0.0.1:4000/v1`) — aliases `fast`/`coder`/`heavy`
  for chat/completion, enforcing mode (local/hybrid) and C1 alias mapping.
- **MCP servers over stdio** — `workspace`, `shell`, `notebook`, `knowledge`,
  `browser`, `reports` (each via `python -m mcp.<name>.server`, declared in
  `manifest.yaml`).

The desktop app never shells out to Ollama directly; all model traffic goes
through the gateway.

## Security model
- **No host desktop access.** GUI automation (click/type/screenshot) runs
  inside a container with Xvfb + VNC (throwaway incognito profile), never on
  the host display. Wayland-safe by construction.
- **Local-first.** Default mode is `local`; no cloud providers are configured
  unless the user opts into `hybrid` (Gemini/Groq only as a last step).
- **Hardened sandbox.** All file/tool execution runs in the same hardened
  containers as `mcp/shell` and `mcp/notebook` (non-root, read-only rootfs,
  no capabilities, no network by default, resource limits).
- **Secret handling.** No secrets persisted; values resolved from `.env` at
  start. Secret scan (gitleaks) runs in pre-commit + CI.
- **Evidence.** Every action records a schema-valid step to
  `runs/<run_id>/manifest.yaml` (C4) with captions and `verified` flags where
  applicable (screenshots).

## How it differs from the CLI/gateway
| | CLI (`uwu`) | Gateway | Desktop (M9, planned) |
|---|---|---|---|
| Interface | Terminal commands | HTTP (OpenAI-compatible) | Graphical window |
| Users | Developers / operators | Agent clients (Cline, Aider, Kilo) | End users |
| MCP access | Via `uwu mcp` | Via MCP clients | Via built-in MCP client |
| Model access | Via gateway aliases | Via gateway aliases | Via gateway aliases |

## Non-goals (out of scope for M9)
- No desktop implementation in v0.1.0.
- No host-level input tools (PyAutoGUI, xdotool).
- No direct Ollama binding from the desktop app.
- No cloud-first defaults; hybrid remains opt-in.

## Open questions (post-v0.1)
- GUI technology (Tauri, Electron, or native).
- Windowing on Wayland vs X11.
- Packaging and distribution.

## Related
- `docs/troubleshooting.md` — "Wayland and GUI automation" (Xvfb + VNC in
  container, never host).
- `docs/hardware.md` — VRAM tiers and context-length trade-offs.
- `mcp/desktop/` — stdio stub (tier T0, no tools, safe to list in config).
