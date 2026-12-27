# PROGRESS

Current state of the build. Read with `DECISIONS.md` and `PLAN.md`.

- **M5 — DONE & APPROVED:** knowledge server tools renamed to `index_path`/`search`/`repo_map`/`get_chunk`; file:line citations; PDF rejection; absolute path confinement; secret deny reused; reindex by path; embed alias documented (local hash embedding, no gateway call).
- **M6 — DONE & APPROVED:** `mcp/browser` server (open/snapshot/click/type/screenshot/close) with Playwright headless Chromium, `aria_snapshot` first, domain allowlist (default localhost/127.0.0.1), throwaway incognito profile, T3 manifest, C4 evidence steps. G4 fixture (`evals/golden/g4/`) with local test site. Browser unit tests pass (9), real-browser G4 end-to-end passes with the confirmation and 3 verified screenshots. Screenshot evidence is marked verified only after the file exists, and relative output paths are confined to the run screenshot directory.
  - `mcp/notebook` server with tools: `list_cells`, `read_cell`, `edit_cell`, `run_cell`, `run_all`, `get_outputs`
  - **Kernel persistence fixed**: cells run in single kernel session in sandbox container; `run_cell` executes all previous cells to build state (variables, imports preserved across cells)
  - Kernel runs inside hardened sandbox (same as `mcp/shell`: non-root, read-only rootfs, no caps, no network, resource limits)
  - Cell images/outputs → evidence (`runs/<id>/screenshots/`, referenced from manifest.yaml)
  - `uwu_evidence` full: `record_screenshot`, `add_claim`, `add_models_used`, schema-valid steps with `step_type` (command, screenshot, tool, note) (C4)
  - Byte-based `cap_output` + `runs/` logs (D16)
  - Tests + README + `manifest.yaml` (C2) for notebook server
  - Updated `sandbox/Dockerfile` with `nbformat`, `jupyter-client`, `ipykernel`, `numpy`, `pandas`, `matplotlib`
  - Updated `docs/clients/kilo.md` with notebook server
  - **G2 golden task fixture fixed**: `evals/golden/g2.ipynb` has real bugs (NaN mean with skipna=False, ZeroDivisionError in scalar loop); `g2_fixed.ipynb` demonstrates fixes
- **All tests pass**: `make check` green (130 passed), `pytest -m integration` passes (30).
- **M8 — DONE:** docs polish, clean-install quickstart, release notes, maintainers guide, desktop-gui stub. `make check` 130 passed, integration 30 passed. No v0.1.0 tag yet (awaiting approval).
- **M8 §12 docs gaps closed:** README.md quickstart + G4 golden-task demo; docs/hardware.md VRAM trade-offs per tier; docs/troubleshooting.md VRAM exhaustion section; docs/clients/cline.md and docs/clients/aider.md usable verified setup guides; mcp/desktop stub (M9 design only). Fixed doc PATH/command issues (`uv run` prefix, `uwu mode --mode`, `uwu gateway start|stop`, `<run_id>.{pdf,docx}`, Aider `openai/fast` + `--mcp`). `make check` 130 passed, `pytest -m integration` 30 passed.
- **M9 — DONE (design only):** `docs/design/desktop-gui.md` expanded into a real design doc (desktop wrapper around MCP servers + gateway, security model, no host desktop access, Wayland-safe via Xvfb+VNC, local-first, no implementation). `mcp/desktop` stub (manifest, server, __init__, README) unchanged — tier T0, no tools, safe to list. `make check` 130 passed, `pytest -m integration` 30 passed.

## Done
- M0 review changes committed + pushed (`0b1cdc3`): D4/D7/D8/D9/D10, SHA pinning,
  `Makefile`, `docs/troubleshooting.md`. All 5 pinned SHAs verified against upstream
  tags; `uv.lock` present with hashes.
- **M1:**
  - Review fix (D13): `uwu doctor --verify-local` now exits **2** with a stderr
    error (was exit 0); test updated. Stale M0 status in `PLAN.md`/`README.md`
    corrected. Docker daemon-reachability deferred to M3.
  - Schemas: `schemas/evidence-1.json` (C4), `workstation-yaml-1.json` (C3),
    `profile-1.json` (C1 profile side, mode+hardware via `kind`).
  - `uwu` CLI (argparse, D11) with subcommands: real `doctor`, `init`; placeholders
    for `mode`/`gateway`/`models` (M2), `sandbox`/`mcp` (M3), `eval`/`report` (M7).
  - `uwu doctor` (+ `--json`, `--verify-local` stub): GPU/VRAM/RAM/session/disk/
    Docker; recommends tier + mode (pure functions, fixture-testable).
  - `uwu init`: `.workstation.yaml`, `AGENTS.md`, folders `runs/ evals/results/ local/`;
    idempotent, `--force` to overwrite.
  - Doctor fixtures `evals/fixtures/doctor/` (6/12/24 GB, CPU-only, X11, Wayland) +
    `tests/test_doctor.py`; `tests/test_init.py`; `tests/validate_schemas.py` now
    validates template + profiles + evidence fixtures.
  - Acceptance PASSED on author machine: `uwu doctor` -> 6.0 GiB VRAM, 31.03 GiB RAM,
    Wayland, 84.3 GiB disk free, Docker ok, tier=vram-6 mode=local.
  - `make check` green: ruff clean, 33 passed. `validate_schemas` OK.
- **M2:**
  - Profiles: `profiles/modes/{local,hybrid}.yaml`, `profiles/hardware/{vram-6,vram-12,vram-24,cpu-only}.yaml` — all schema-valid.
  - Gateway selection (D8): **llama-swap selected** over LiteLLM and thin custom router. Comparison + evidence recorded in `DECISIONS.md`.
  - Gateway config generation: Jinja2 template `gateway/templates/llama-swap-config.yaml.j2` → `gateway/generated/config.yaml` (git-ignored). Uses Ollama peer for local models.
  - `uwu mode local|hybrid` (regen + restart gateway), `uwu gateway start|stop|status|config|validate` (hardened container), `uwu models list|suggest|pull|bench`.
  - Providers (hybrid): Gemini + Groq configured as llama-swap peers in `gateway/providers.yaml`; keys loaded from `.env` and embedded in generated config.
  - Mock OpenAI-compatible model server at `tests/mock_server/server.py` for CI (no GPU).
  - `uwu doctor --verify-local` implemented: exit 0 only when local-only verified (checks mode, config, container env, listener binding, effective config, endpoint).
  - Integration tests: `tests/test_gateway.py` covers config generation, validation, verify_local, mock server.
  - `MODULES.md` updated with llama-swap v277 (2026-11-27).
  - Commit `23f46f6`, tag `v0.1.0-M2` pushed. CI green.
  - **M2 acceptance (2026-12-05):** fixed C1 alias mapping (selectors → Ollama
    peer), loopback `-listen`, proxy base (no `/v1`), non-empty key env, `ss`
    local-addr parse, dropped broken `/config` check (D17); bench URL now
    per-call + tests assert success/tokens/tool-call (D18). Real run on RTX 3060
    (local `vram-6`, `fast` → `qwen3:4b` via real Ollama through the gateway):
    context **3303 tokens**, tool-call `get_weather`/`Tokyo` **510 tokens**,
    `uwu doctor --verify-local` **VERIFIED**. Artifact
    `evals/results/m2-acceptance-2026-12-05.json` (git-ignored store). Commits
    `578926e`, `1d87713`, `ee21cbd`; `make check` green (77 passed),
    `pytest -m integration` 22 passed.
- **M3 — DONE (approved):**
  - `src/uwu/sandbox.py` (ephemeral hardened containers: Python/Node/Bash) +
    `src/uwu/mcp.py` (server lifecycle); `uwu sandbox`/`uwu mcp` wired in CLI.
  - Schemas/templates extended with `sandbox`/`mcp` sections; tests added.
  - CI fix (D14): containers run as host UID:GID (`container_user()`) so
    `allow_write` bind mounts are writable on CI (runner uid 1001) and locally.
  - Security-review fixes (D15): workspace_root confined to project; MCP env
    values no longer persisted (names only, resolved from `.env`); host/bridge
    net gated behind C5 T3 `--approve-network`. Tests added for all three.
  - Feature completion (D16): `mcp/workspace` (read/write/list/search/git_*) +
    `mcp/shell` (run in sandbox) servers with `manifest.yaml`; shared
    `src/uwu/evidence/` (C4, schema-valid steps); output cap (8 KB, byte-based)
    saving full output under `runs/<id>/logs/` (always, incl. plain sandbox runs);
    secret-content denial in workspace (private keys, AKIA/AIza/sk-, API-key
    patterns); `schemas/manifest-1.json` (C2) + validation; `sandbox/Dockerfile` +
    `compose.yaml`; `docs/clients/kilo.md`; `mcp` SDK pinned 2.3.0. Security/
    behavior tests added (denied filenames, secret contents, traversal, symlink,
    cap + full-log path, workspace/shell tools, evidence-vs-schema).
- **M4 — DONE (fixed):**
  - `mcp/notebook` server: `list_cells`, `read_cell`, `edit_cell`, `run_cell`, `run_all`, `get_outputs`
  - **Kernel persistence fixed**: executes all previous code cells in single kernel session in sandbox container
  - Kernel execution via `jupyter_client` in hardened sandbox container
  - Screenshot/image evidence: base64 images from cell outputs saved to `runs/<id>/screenshots/` + `record_screenshot` manifest steps
  - `uwu_evidence` extended: `record_screenshot`, `add_claim`, `add_models_used`, `record_step` with `step_type` (command, screenshot, tool, note)
  - Evidence schema validation: all step types match `schemas/evidence-1.json`
  - Tests: `tests/test_notebook.py` (20 tests, 5 integration)
  - **G2 fixture fixed**: `evals/golden/g2.ipynb` has real bugs (NaN mean with skipna=False, ZeroDivisionError in scalar loop); `g2_fixed.ipynb` demonstrates fixes
  - `sandbox/Dockerfile` updated with notebook dependencies (numpy, pandas, matplotlib)
  - `docs/clients/kilo.md` updated with notebook server config
  - `make check` green (97 passed), `pytest -m integration` 27 passed
- **M5 — DONE & APPROVED:** knowledge server (`mcp/knowledge`) with `index_path`/`search`/`repo_map`/`get_chunk`, file:line citations, PDF rejection, absolute-path confinement, secret deny reused, reindex-by-path replaces docs, local token-hash embeddings. `tests/test_knowledge.py` added; G3 fixture at `evals/golden/g3/`.
- **M6 — DONE & APPROVED:** `mcp/browser` server + G4 fixture (`evals/golden/g4/` with local test site); `make check` green.
- **M7 — DONE:** `mcp/reports.build(run_id, format)` reads only the manifest; rejects claims without evidence and screenshots without caption/verified flag; path-confined to runs/<run_id>/ and evals/results/; renders PDF via reportlab + DOCX via python-docx. `uwu report build` and `uwu eval run G4 --mock` wired in CLI; mock model is queried and its response recorded as evidence. G5 acceptance verified: `uwu eval run G4` produces PDF + DOCX in `evals/results/`. `uwu eval run` supports G4 and G5 (G5 routes to G4). `tests/test_reports.py` added (unit + integration incl. traversal/symlink escape). `make check` green (130 passed), `pytest -m integration` green (30 passed). CI eval job runs harness against mock model.

## Resume commands (for M6 / M7)
```
cd /home/daria/Workspace/projects/ai-workstation
git status
make sync
make check
pytest -m integration
```

## Blockers
- None.

(End of file - total 120 lines)