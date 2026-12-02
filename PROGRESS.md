# PROGRESS

Current state of the build. Read with `DECISIONS.md` and `PLAN.md`.

## Now
- Milestone: **M0 — Bootstrap** (in progress).
- Goal: repo skeleton, core docs, license, pre-commit, CI skeleton, first push.

## Done
- Verified environment: uv 0.13.9, Python 3.12.3, Docker 29.9.2 / compose v5.5.1,
  git 2.43.0, Wayland, RTX 3060 Laptop 6 GB, user in `docker` group.
- `gh` absent; SSH auth to GitHub OK as `ayahezam`.
- Answers to BUILD_BRIEF §16 recorded in `PLAN.md` §2 and `DECISIONS.md` D1–D6.

## Next
- Finish M0 files (README, CONTRACTS, MODULES, ARCHITECTURE, CONTRIBUTING,
  SECURITY, CODE_OF_CONDUCT, CHANGELOG, templates).
- `git init` → branch `main` → SSH remote → commit → push → tag `v0.1.0-M0`.
- Run local acceptance (ruff, pytest placeholder, gitleaks if available).

## Resume commands
```
cd /home/daria/Workspace/projects/ai-workstation
git status
uv sync --extra dev
uv run ruff check .
uv run pytest
```

## Blockers
- None yet. (CI green must be confirmed by human in Actions tab — no `gh`.)