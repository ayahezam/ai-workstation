# Orion

**Orion** (`ai-workstation`) is an open-source, local-first, modular framework
that lets one person run, on consumer hardware and with free tools only:

- coding agents on real projects,
- notebook work and data analysis,
- document and repository understanding with citations,
- browser and GUI automation that records evidence,
- and technical reports built from that evidence.

> Status: **v0.1.0-dev (M1).** Not yet usable. See `PLAN.md` and `PROGRESS.md`.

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
_Coming at M8._ Install from README on Ubuntu 24.04 / Pop!_OS 24.04.

## Module table
See `MODULES.md`.

## Golden tasks
G1–G6, see `evals/golden/` (defined across M3–M7).

## Honest limits
- 6 GB VRAM: one resident chat model, embeddings on CPU, short contexts.
- Linux only in v0.1.
- Local models can emit malformed tool calls; `uwu models bench` tests this.

## License
Apache-2.0 — see `LICENSE`.