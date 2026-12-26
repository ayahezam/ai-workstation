# Orion

**Orion** (`ai-workstation`) is an open-source, local-first, modular framework
that lets one person run, on consumer hardware and with free tools only:

- coding agents on real projects,
- notebook work and data analysis,
- document and repository understanding with citations,
- browser and GUI automation that records evidence,
- and technical reports built from that evidence.

> Status: **v0.1.0 (M8).** See `PLAN.md` and `PROGRESS.md`.

## Why
Agent projects die (Roo Code was archived 15 May 2026). Orion keeps five
contracts fixed (C1–C5) and makes every module replaceable. Plain files, verify
don't trust, safe by default, no telemetry, no secrets in the repo.

## Two modes
- **local** — nothing leaves the machine.
- **hybrid** — local first; free cloud models (Gemini, Groq) only as a last
  step, only for projects that allow it. Free tiers may train on inputs.

## Hardware tiers
`vram-6`, `vram-12`, `vram-24`, `cpu-only` (`profiles/hardware/`).

## Quickstart (10 min)
1. Install: see `docs/install.md` (Ubuntu 24.04 / Pop!_OS 24.04).
   ```bash
   git clone git@github.com:ayahezam/ai-workstation.git
   cd ai-workstation
   uv sync --extra dev --extra notebook --extra knowledge --extra browser --extra reports --extra mcp
   uv run playwright install chromium
   docker build -t uwu-sandbox:latest sandbox/
   cp .env.example .env   # fill keys for hybrid mode only
   uv run uwu doctor
   uv run uwu init /path/to/your/project
   uv run uwu gateway start
   uv run uwu doctor --verify-local
   ```
2. Verify the install: `make check` (lint + format + unit tests) and
   `env -u PYTHONPATH uv run pytest -m integration`.

## Golden-task demo (G4 — browser)
Run the M6 golden task against the mock model (no GPU needed):
```bash
UWU_WORKSPACE_ROOT=$PWD uv run uwu eval run G4 --mock
```
Acceptance: `evals/results/` contains `<run_id>.pdf` and `<run_id>.docx`
built from the run manifest, where `<run_id>` is the run directory under
`runs/`, and the manifest's three screenshot steps are captioned and
`verified: true`. See `evals/golden/g4/README.md` for the task and
`docs/clients/kilo.md` for wiring MCP servers to an agent client.

## Module table
See `MODULES.md`.

## Golden tasks
G1–G5, see `evals/golden/` (M3–M7).

## Honest limits
- 6 GB VRAM: one resident chat model, embeddings on CPU, short contexts.
- Linux only in v0.1.
- Local models can emit malformed tool calls; `uv run uwu models bench` tests this.

## License
Apache-2.0 — see `LICENSE`.
