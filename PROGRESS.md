# PROGRESS

Current state of the build. Read with `DECISIONS.md` and `PLAN.md`.

## Now
- Milestone: **M3 — DONE (approved by human).** Sandbox + MCP implemented
  (D14 host UID, D15 security fixes, D16 feature completion: `mcp/workspace` +
  `mcp/shell`, `uwu_evidence` C4, byte-based output cap with `runs/` logs,
  secret-content denial, manifest schema C2, Dockerfile/Compose, kilo docs).
  **CI green; G1 accepted by human.**
- **M2 acceptance recorded (2026-12-05):** real Ollama run + `verify-local`
  VERIFIED; see Done/M2 and `evals/results/m2-acceptance-2026-12-05.json`.
- Next: start **M4** (`uwu_evidence` full + `notebook` server; acceptance G2).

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

## Resume commands (for M3)
```
cd /home/daria/Workspace/projects/ai-workstation
git status
make sync
make check
uv run uwu doctor
uv run uwu doctor --verify-local
uv run uwu mode --show
uv run uwu gateway status
uv run uwu models list
uv run python -m tests.validate_schemas
```

## Blockers
- None. CI green; M3 approved by human; G1 accepted; M2 acceptance recorded.
- Note (non-blocking): Ollama's runner bootstrap discovery reported 0 GPU
  devices on this host (CPU inference); unrelated to Orion.
- Next milestone: M4 (notebook server + `uwu_evidence` full; acceptance G2).