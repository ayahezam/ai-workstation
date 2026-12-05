# Fresh-session prompt — M4 (`uwu_evidence` full + `notebook` server, acceptance G2)

Copy everything below the line into a new Kilo session in this repo
(`/home/daria/Workspace/projects/ai-workstation`, branch `main`, clean, M2+M3 pushed).

---

You are working ON the Orion framework (CLI `uwu`). Read first, before acting:
`PROGRESS.md`, `DECISIONS.md`, `PLAN.md` §3 (M4) + §14, `CONTRACTS.md` (C2, C4),
`AGENTS.md`, `BUILD_BRIEF.md` (§14 Definition of Done, golden tasks G1–G6),
`schemas/evidence-1.json`, `schemas/manifest-1.json` (if present),
`src/uwu/evidence/__init__.py`, `src/uwu/sandbox/`, and the existing MCP servers
`mcp/shell` + `mcp/workspace` (use them as the template for structure, manifest,
output cap, evidence recording, Dockerfile/Compose).

## Goal
Implement **M4**: `uwu_evidence` (full) + `mcp/notebook` server.
Acceptance: **G2 passes** — "a notebook with a preprocessing inconsistency and a
runtime error: fix both and explain" (BUILD_BRIEF §14 / PLAN §3 M4).

## M4 deliverables (from PLAN §3 M4)
- `mcp/notebook` tools: `list`, `read`, `edit`, `run`, `run_all`, `get_outputs`.
  - `nbformat` + `jupyter_client`; kernel runs **inside the sandbox** (same
    hardening as `mcp/shell`: loopback, cap, no host writes, no secrets).
  - Cell images / outputs → **evidence** (saved under `runs/<id>/screenshots`,
    referenced from `manifest.yaml`).
- `uwu_evidence` "full": screenshot recording, `claims`, `models_used`, and
  manifest steps that stay schema-valid (`schemas/evidence-1.json`). Keep the
  existing byte-based `cap_output` + `runs/` full-log behavior (D16).
- Tests + README for the notebook server (milestone rule: no module without
  tests + README). Add a `manifest.yaml` per server (C2).
- Wire `notebook` into the compose/Dockerfile and `uwu`/client docs as the other
  servers are.

## GPU / Ollama state — DO NOT re-debug (confirmed working)
- The GPU works. A **root-owned** `ollama serve` on `127.0.0.1:11434` detects
  `library=CUDA compute=8.6 name=CUDA0 "NVIDIA GeForce RTX 3060 Laptop GPU"`
  (~5.6 GiB free). Graphics mode is **hybrid** (Pop!_OS `system76-power`).
- Earlier "CPU-only" was a **hybrid-switch timing** issue plus a *user-level*
  `ollama serve` launched from a ROS-polluted shell
  (`LD_LIBRARY_PATH`/`PYTHONPATH` had `/opt/ros/jazzy`). It is NOT an Orion bug.
- If a task needs models: the gateway is a **host** process (PLAN §5.1);
  containers reach it via the host, **never** expose Ollama. Use the
  `UWU_GATEWAY_URL` env (read per call) or the `fast`/`coder`/... aliases.
- Note: a root `ollama run llama3.2:1b` may be stuck and the root serve uses
  `/root/.ollama` (so `ollama list` as your user can be empty). G2 (fix a
  notebook) does not require model inference; don't block on Ollama.

## M2 acceptance context (already done — don't redo)
- Gateway config now emits **C1 aliases as `selectors`** (llama-swap has no
  top-level `aliases:` map), passes **`-listen 127.0.0.1:4000`** (no `listen:`
  config key), uses **proxy base without `/v1`**, and the **CPU image** for all
  tiers (llama-swap only proxies). See D17.
- `bench.py` reads `UWU_GATEWAY_URL` **per call**; bench tests assert
  success/tokens/tool-call. `verify_local` fixed (ss field 3, no `/config`
  check, non-empty key env). See D18. Artifact
  `evals/results/m2-acceptance-2026-12-05.json`.

## Working rules (AGENTS.md)
- Plan → small steps → verify each. Run commands/tests yourself; never claim a
  success you did not observe.
- Keep `PROGRESS.md` current after every task (done / next / resume / blockers).
- Log every non-trivial choice in `DECISIONS.md` (context, options, choice,
  consequences). A contract change needs an entry **and** a version bump.
- Conventional commits (`feat:`/`fix:`/`test:`/`docs:`/`chore:`), small. Never
  force-push or rewrite history. Never commit secrets/.env/runs/.
- Tests ship with code. Verify with `make check` and
  `env -u PYTHONPATH uv run pytest -m integration`.
- Three strikes: if a step fails three times, stop, write the blocker in
  `PROGRESS.md`, and ask the human.
- Ask before `sudo`, system packages, downloads >2 GB, credentials, or any
  contract (C1–C5) ambiguity.

## Definition of done for M4
- `mcp/notebook` implemented with tests + README + manifest; kernel sandboxed;
  images → evidence.
- `uwu_evidence` full (screenshots/claims/models_used) schema-valid.
- **G2 passes**: the fixture notebook's preprocessing inconsistency AND runtime
  error are both fixed and explained, with evidence in the manifest.
- `make check` green; `pytest -m integration` green; PROGRESS/DECISIONS updated.