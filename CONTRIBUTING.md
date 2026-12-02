# Contributing to Orion

Thanks for helping. Orion is local-first and modular; keep it that way.

## Setup
```
uv sync --extra dev
pre-commit install
```

## Workflow
- Read `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `PLAN.md`.
- Small conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Tests ship with code. Run `uv run ruff check . && uv run pytest`.
- Log non-trivial choices in `DECISIONS.md`. Contract changes need an entry and
  a version bump (see `CONTRACTS.md`).
- Never commit secrets, `runs/`, `.env`, weights, or private screenshots.

## Dependencies & supply chain (D9)
- Python deps are locked by `uv.lock` **with hashes**. Do not hand-edit the lock.
- **Release-age cooldown:** do not adopt a dependency release younger than
  **14 days** (default) before bumping. Record the version + date in `MODULES.md`.
- GitHub Actions and pre-commit hooks are pinned by **commit SHA**, not tags.
  Update SHAs only as a reviewed change.
- CI runs with `permissions: contents: read`.

## Adding/replacing a module
Follow `docs/adding-a-module.md` and the replacement protocol: install beside
the incumbent, run golden tasks, switch, keep the old one two weeks, update
`MODULES.md`.

## Security
See `SECURITY.md`. Report vulnerabilities privately; do not open public issues.