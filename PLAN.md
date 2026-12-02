# PLAN — ai-workstation

Status: see `PROGRESS.md` for the current state (source of truth).
This file is the master plan. Read with `PROGRESS.md` (current state) and
`DECISIONS.md` (choices made). If context resets, read those three first.

---

## 1. What we are building

A local-first, modular framework (**Orion**, CLI `uwu`) that runs coding
agents, notebooks, knowledge/reasoning over repos, browser automation with
evidence, and report generation — on consumer hardware, free tools only.

Five fixed contracts (C1–C5), everything else replaceable:

- **C1** Model gateway (OpenAI-compatible `/v1`, aliases only).
- **C2** MCP tool servers (sandboxed, capped output, evidence-recording).
- **C3** Instruction layer (`AGENTS.md`, `.workstation.yaml`).
- **C4** Evidence format (`runs/<run_id>/manifest.yaml` + schema).
- **C5** Isolation & permission tiers (T0–T4, Docker sandbox).

Two modes (`local`, `hybrid`) × four hardware tiers (`vram-6/12/24`, `cpu-only`).

Definition of Done = BUILD_BRIEF §14. Milestones = §11.

---

## 2. Answers from you (BUILD_BRIEF §16) — RESOLVED at M0

| # | Question | Decision |
|---|----------|----------|
| 1 | Project + CLI name | **Orion**, CLI **`uwu`** (repo dir stays `ai-workstation`) |
| 2 | License | **Apache-2.0** |
| 3 | GitHub repo + visibility | `github.com/ayahezam/ai-workstation`, **private** until security review |
| 4 | Python tooling | **`uv`** (0.13.9 verified, pinned in `MODULES.md`) |
| 5 | Cloud providers (hybrid) | **Gemini** (primary) + **Groq** (secondary) wired directly via LiteLLM; **OpenRouter** optional adapter later. Provider config stays modular. Keys in `.env` (agent never sees). Free-tier privacy warning required; cloud only for projects whose `.workstation.yaml` allows it. |
| 6 | v0.1 scope | **Linux only** (Ubuntu 24.04 / Pop!_OS 24.04) |

Confirmations:
- **A. Git auth.** `gh` NOT installed; SSH key `id_ed25519` authenticates as `ayahezam`. Push via SSH remote. Release notes via `RELEASE_NOTES.md` (no `gh`).
- **B. Docker.** User in `docker` group; `docker compose` allowed without sudo.
- **C. Downloads > 2 GB.** Ask per-model with exact size at M2/M6.
- **D. sudo.** Allowed during build; **must ask once the project works.** No `curl|sh` without exact-command approval.

---

## 3. Milestone plan (BUILD_BRIEF §11)

Each milestone: implement → run its acceptance tests → update `PROGRESS.md` +
`DECISIONS.md` (+ `MODULES.md` when a dependency is pinned) → commit
(`feat:`/`test:`/`docs:`/`chore:`) → push → tag. **CHECKPOINT = stop and wait.**

### M0 — Bootstrap *(CHECKPOINT: plan approval)*
- Repo skeleton per §8 (all dirs/files, `.gitignore` covering `runs/`, `.env`,
  `gateway/generated/`, `local/`).
- `AGENTS.md` (rules for agents working **on** the repo), `PLAN.md` (this),
  `PROGRESS.md`, `DECISIONS.md`, `CONTRACTS.md` skeleton (C1–C5 headings +
  change rules), `LICENSE` (after #2), `README.md` stub.
- `.pre-commit-config.yaml` (ruff + secret scan, tool verified at M0),
  `.github/workflows/` CI skeleton (lint + tests + schema + secret scan jobs).
- Verify + pin `uv` version; record in `MODULES.md`.
- Acceptance: first push done; CI green (or Actions tab shows run — `gh` absent, human checks tab).
- **Stop for plan approval before any code beyond skeleton.**

### M1 — Schemas, `uwu` skeleton, `uwu doctor`, `uwu init`
- `schemas/evidence-1.json`, `workstation-yaml-1.json`, `profile-1.json`.
- `uwu` CLI skeleton (argparse/typer — decided at M1, logged).
- `uwu doctor` (+ `--json`, `--verify-local` stub): GPU/VRAM/RAM/session/disk/
  Docker/graphics; recommend tier+mode.
- `uwu init`: `.workstation.yaml`, copy `templates/AGENTS.md`, make folders.
- Doctor unit tests from recorded fixtures: 6/12/24 GB, CPU-only, X11, Wayland.
- Acceptance: `uwu doctor` on author machine reports ~6 GB, ~31 GiB, Wayland,
  disk free; tests pass.

### M2 — Profiles, gateway, `uwu mode`, `uwu gateway`, `uwu models`, mock backend *(CHECKPOINT)*
- `profiles/modes/{local,hybrid}.yaml`, `profiles/hardware/*.yaml` (schema-valid).
- **Gateway selection (D8):** compare **LiteLLM vs llama-swap vs thin custom
  router** on supply-chain risk (LiteLLM compromise history: Mar + 21 Oct 2026,
  verify), config fit, C1 alias/context support. Record in `DECISIONS.md`.
- Generated config into `gateway/generated/` (git-ignored).
- **Gateway runs in a hardened container (D7, overrides §5.1):** host networking,
  read-only rootfs, non-root, mounts only generated config + needed keys.
- `uwu mode local|hybrid` (regen + restart gateway only), `uwu gateway start|stop|
  status` (container), `uwu models list|suggest|pull|bench`.
- Providers (hybrid, keys in `.env`): **Gemini** + **Groq** (D4);
  OpenRouter optional adapter later. Modular `gateway/providers.yaml`.
- Mock OpenAI-compatible model server with scripted tool calls (CI, no GPU).
- Context-length test (prompt near limit) + tool-call bench.
- Acceptance: aliases answer through gateway on real Ollama; context + tool-call
  bench run; `uwu doctor --verify-local` passes (smart fails, only localhost).

### M3 — `workspace` + `shell` servers, sandbox compose, tiers, Kilo docs *(CHECKPOINT)*
- `mcp/workspace` (read/write/list/search/git_*), `mcp/shell` (run in container).
- Shared `uwu_evidence`; `manifest.yaml` per server; output cap + truncation marker.
- `sandbox/` compose + Dockerfile (non-root, workspace volume, no host secrets,
  resource limits, no GPU).
- Security tests: path traversal, symlink escape, denied filenames, output cap.
- `docs/clients/kilo.md`.
- Acceptance: security tests pass; **you run G1 from Kilo**.

### M4 — `uwu_evidence` (full) + `notebook` server
- `mcp/notebook`: list/read/edit/run/run_all/get_outputs; nbformat +
  jupyter_client; kernel in sandbox; images → evidence.
- Acceptance: **G2 passes** (fix preprocessing inconsistency + runtime error).

### M5 — `knowledge` server *(CHECKPOINT)*
- `mcp/knowledge`: index_path/search/repo_map/get_chunk; SQLite; embeddings via
  `embed` alias on CPU; citations `file:line`.
- Acceptance: **G3 passes** (repo summary, every claim cites a file).

### M6 — `browser` server + test site
- `mcp/browser`: open/snapshot/click/type/screenshot/close; Playwright in
  container; accessibility snapshot first; domain allowlist; throwaway profile.
- Bundled local test site; Xvfb + VNC (never host desktop, Wayland-safe).
- Acceptance: **G4 passes** with 3 verified screenshots.

### M7 — `reports` server, `uwu report`, `uwu eval run`
- `mcp/reports.build(run_id, format)` reads only the manifest; rejects claims
  without evidence and screenshots without caption.
- `uwu report build`, `uwu eval run [G1..G6]` → `evals/results/`.
- Acceptance: **G5 passes** (PDF + DOCX from G4 manifest); eval harness runs in
  CI against mock model.

### M8 — Docs polish, clean-install quickstart, release `v0.1.0` *(CHECKPOINT)*
- All §12 docs exist with commands actually run; quickstart tested from clean
  Ubuntu 24.04; `docs/maintainers.md` (UI settings list).
- Acceptance: §14 satisfied; secret scan + CI green on `main`; tag `v0.1.0`,
  release notes (`gh release create` if `gh` authed, else `RELEASE_NOTES.md`).

### M9 — Desktop/GUI design only
- `docs/design/desktop-gui.md` + `mcp/desktop` stub. No implementation.

---

## 4. Working rules I will follow (BUILD_BRIEF §4, §13)

- Plan → small steps → verify; never claim unrun success.
- Keep `PROGRESS.md` current every task; log non-trivial choices in `DECISIONS.md`.
- Verify package/version/flag facts at time of use; pin + date in `MODULES.md`.
- Ask before: `sudo`, system packages, downloads > 2 GB, credentials, license/
  naming, contract-touching ambiguity. Three strikes → stop + ask.
- Conventional commits, small; one tag per milestone; never force-push.
- Never do §13: no secrets, no `sudo`/`curl|sh` unapproved, no history rewrite,
  no writes outside project, no hardcoded model names, no telemetry, no silent
  contract change, no committing weights/`runs/`/`.env`/private screenshots.

---

## 5. Risks & mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| 6 GB VRAM too small for `coder` 7B + context | G1/G3 may fail locally | Short context for 7B or 3B with longer ctx; embeddings on CPU; document trade-off; benchmark before committing alias |
| Ollama localhost unreachable from container | shell/notebook/browser can't use models in-sandbox | Gateway is a **host** process (§5.1); containers talk to gateway via host, never expose Ollama |
| Small models emit malformed tool calls | agents fail golden tasks | `uwu models bench` includes tool-call test; keep ~8–10 tools/agent; mock server for CI |
| Wayland breaks host input tools | GUI automation fails | Xvfb + VNC inside container, never host (§5.7) |
| LiteLLM/llama-swap churn or config drift | gateway breaks on update | Pin version; generated config only; record in `MODULES.md`; fallback documented |
| **Supply-chain compromise of a dependency** (e.g. LiteLLM Mar + 21 Oct 2026) | malicious code in build/runtime | Pin by SHA + hashes (`uv.lock`), release-age cooldown, prefer low-dependency/auditable gateway; compare at M2 (D8) |
| Dependency abandonment (Roo Code lesson) | project rots | `MODULES.md` risk column + replacement protocol (§12) |
| Secret leakage via logs/screenshots/manifests | security failure | Redaction, secret scan pre-commit+CI, browser throwaway profile, never log `.env` |
| Local-mode egress leak | privacy guarantee broken | Sanitized env, no cloud in generated config, `--verify-local`, optional nftables/ufw recipe |
| Download size / time (models, Playwright) | stalls, disk pressure | Ask per >2 GB download; pin versions; document sizes |
| Contract drift across milestones | rework | Additive-only within major; adapter + major bump for breaking; `DECISIONS.md` entry |
| CI without GPU | golden tasks can't run in CI | Mock model server + plumbing tests in CI; real golden tasks on author machine |

---

## 6. Resume protocol

1. Read `PROGRESS.md`, `DECISIONS.md`, this file.
2. Find current milestone in `PROGRESS.md`; run its resume commands.
3. Continue small steps; update `PROGRESS.md` after each task.