# PROGRESS

Current state of the build. Read with `DECISIONS.md` and `PLAN.md`.

## Now
- Milestone: **M0 — Bootstrap: DONE.** Awaiting human review (CHECKPOINT).
- Next: **M1 — Schemas, `uwu` skeleton, `uwu doctor`, `uwu init`, doctor fixtures.**

## Done
- Verified environment: uv 0.13.9, Python 3.12.3, Docker 29.9.2 / compose v5.5.1,
  git 2.43.0, Wayland, RTX 3060 Laptop 6 GB, user in `docker` group.
- `gh` absent; SSH auth to GitHub OK as `ayahezam`.
- Answers to BUILD_BRIEF §16 recorded in `PLAN.md` §2 and `DECISIONS.md` D1–D6.
- M0 files: skeleton, AGENTS/PLAN/PROGRESS/DECISIONS/CONTRACTS, Apache-2.0
  LICENSE, README/MODULES/ARCHITECTURE/CONTRIBUTING/SECURITY/CODE_OF_CONDUCT/
  CHANGELOG, pyproject (uv/hatchling), pre-commit (ruff 0.17.6 + gitleaks
  8.30.1), .env.example, .gitignore, CI skeleton, `uwu` CLI stub + smoke tests.
- Local acceptance PASSED: `ruff check` clean, `ruff format --check` clean,
  `pytest` 2 passed, `validate_schemas` OK.
  (Local note: pytest needs `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` here because the
  machine's ROS `/opt/ros/jazzy` pytest plugin autoloads; CI is unaffected.)
- First push to `main` done; tag `v0.1.0-M0` pushed.

## Next
- M1: write `schemas/{evidence-1,workstation-yaml-1,profile-1}.json`; `uwu`
  subcommands; `uwu doctor` (+`--json`,`--verify-local` stub); `uwu init`;
  doctor fixtures (6/12/24 GB, CPU-only, X11, Wayland) + tests.

## Resume commands
```
cd /home/daria/Workspace/projects/ai-workstation
git status
uv sync --extra dev
uv run ruff check .
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run pytest
```

## Blockers
- None. CI green must be confirmed by human in the Actions tab (no `gh`).