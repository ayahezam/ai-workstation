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

## Adding/replacing a module
Follow `docs/adding-a-module.md` and the replacement protocol: install beside
the incumbent, run golden tasks, switch, keep the old one two weeks, update
`MODULES.md`.

## Security
See `SECURITY.md`. Report vulnerabilities privately; do not open public issues.