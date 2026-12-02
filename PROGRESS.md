# PROGRESS

Current state of the build. Read with `DECISIONS.md` and `PLAN.md`.

## Now
- Milestone: **M1 — DONE.** Awaiting human review (CHECKPOINT before M2).
- Next: **M2 — Profiles, gateway (hardened container), `uwu mode`, `uwu gateway`,
  `uwu models`, mock backend.** M2 is a CHECKPOINT.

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

## Next
- M2 (CHECKPOINT): profiles/modes/{local,hybrid}.yaml + profiles/hardware/*.yaml
  (schema-valid); gateway selection (D8: LiteLLM vs llama-swap vs thin router,
  supply-chain); hardened-container gateway (D7); `uwu mode|gateway|models`; mock
  OpenAI server; context + tool-call bench; `uwu doctor --verify-local`.

## Resume commands
```
cd /home/daria/Workspace/projects/ai-workstation
git status
make sync
make check
uv run uwu doctor
uv run python -m tests.validate_schemas
```

## Blockers
- None. CI green must be confirmed by human in the Actions tab (no `gh`).
- M1 CHECKPOINT: stop for human review before starting M2.