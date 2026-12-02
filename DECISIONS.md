# DECISIONS

Log of non-trivial choices. Format: context, options, choice, consequences.
A contract change needs an entry here **and** a major version bump.

---

## D1 — Project and CLI naming (M0)
- Context: BUILD_BRIEF §16 Q1. Framework brand + CLI command.
- Options: keep `ai-workstation`/`wk`; rename.
- Choice: brand **Orion**, CLI **`uwu`**. Repo dir stays `ai-workstation`
  (GitHub repo already created). Python package `src/uwu/`, shared libs
  `uwu_evidence`, etc.
- Consequences: all docs/CLI examples use `uwu`. `wk` references in the brief
  map to `uwu`.

## D2 — License (M0)
- Context: §16 Q2. Need explicit patent grant for a framework meant to be
  embedded/replaced.
- Options: MIT, Apache-2.0.
- Choice: **Apache-2.0** (human decision).
- Consequences: `LICENSE` is Apache-2.0; classifier set accordingly.

## D3 — Python tooling (M0)
- Context: §16 Q4, §7. Need current recommended installer.
- Verified: `uv 0.13.9`, Python 3.12.3 on author machine (2026-12-02).
- Choice: **`uv`**. `pyproject.toml` uses hatchling backend; `[tool.uv]`.
- Consequences: CI uses `astral-sh/setup-uv`; pinned in `MODULES.md`.

## D4 — Cloud providers for hybrid mode (M0, revised at M1)
- Context: §16 Q5, §6. Free-tier providers, privacy.
- Choice: **Gemini** (primary) + **Groq** (secondary) as the cloud **providers**
  for hybrid mode. **OpenRouter** optional adapter later. Provider config modular
  in `gateway/providers.yaml`; keys only in `.env`.
- **Scope limit (revised):** this fixes the *providers only*. It does **not**
  choose the gateway software — that stays open until M2 (see D8).
- Consequences: free-tier inputs may be used for training — docs must warn;
  cloud escalation only for projects whose `.workstation.yaml` allows it.

## D5 — v0.1 scope (M0)
- Context: §16 Q6.
- Choice: **Linux only** (Ubuntu 24.04 / Pop!_OS 24.04). macOS/Windows out.
- Consequences: classifiers/CI target Linux; Wayland notes required.

## D6 — Git remote and CI visibility (M0)
- Context: §15. `gh` is **not installed**; SSH key `id_ed25519` authenticates
  as `ayahezam`.
- Choice: push via **SSH** remote `git@github.com:ayahezam/ai-workstation.git`.
  Repo is **private**. Release notes via `RELEASE_NOTES.md` (no `gh`).
- Consequences: human checks the Actions tab for CI status; M8 release is a
  manual paste unless `gh` is installed later.

## D7 — Gateway runs in a hardened container (M1, overrides BUILD_BRIEF §5.1)
- Context: §5.1 says the gateway is a **host process** so it can reach a
  host-installed Ollama. Human override: security hardening wins.
- Options: (a) host process (brief default); (b) hardened container.
- Choice: **hardened container** — host networking (so it can reach Ollama on
  `127.0.0.1` without exposing it), **read-only root filesystem**, **non-root**
  user, mounting **only** the generated config and needed keys. No other host
  paths.
- Consequences: `uwu gateway` manages a container, not a bare process. Ollama
  still bound to localhost; container reaches it via host networking. Local-mode
  guarantee unchanged (sanitized env, no cloud backends). Update ARCHITECTURE at M2.

## D8 — Gateway software: open until M2 (M1)
- Context: human note — LiteLLM was compromised in March and again on
  21 Oct 2026 (reported; verify at M2). Supply-chain risk is now a first-class
  criterion.
- Choice: **defer** gateway selection to M2. Candidates: **LiteLLM**, **llama-swap**,
  and a **thin custom router**. Evaluate on supply-chain risk (compromise
  history, release cadence, dependency tree, maintainer count), config fit, and
  the C1 alias/context requirements. Record result + evidence in `DECISIONS.md`.
- Consequences: M2 acceptance includes this comparison; no gateway dependency
  is pinned before then.

## D9 — Supply-chain pinning (M1)
- Context: human directive. Reproducible, tamper-evident builds.
- Choice:
  - Python deps locked by **`uv.lock` with hashes**; **release-age cooldown**
    (do not adopt a release younger than a set age, default 14 days) before
    bumping.
  - **GitHub Actions pinned by commit SHA** (not tags).
  - **pre-commit hooks pinned by commit SHA** (`# frozen:` via
    `pre-commit autoupdate --freeze`).
  - CI `permissions: contents: read` (already set).
- Consequences: bumps are deliberate, reviewed changes; `MODULES.md` records
  versions + dates. Cooldown may delay adopting fresh fixes — accepted trade-off.

## D10 — `make test` unsets PYTHONPATH (M1)
- Context: on the author machine the ROS `/opt/ros/jazzy` pytest plugin autoloads
  and breaks collection. The `PYTEST_DISABLE_PLUGIN_AUTOLOAD` workaround is a
  local hack; a clean env is better.
- Choice: `make test` runs `env -u PYTHONPATH ... pytest`. Documented in
  `docs/troubleshooting.md`.
- Consequences: reproducible local runs; CI unaffected (no ROS).

## D11 — CLI framework: argparse (M1)
- Context: PLAN §3 left "argparse vs typer" open for M1.
- Options: (a) argparse (stdlib, zero deps); (b) typer (nicer UX, adds deps).
- Choice: **argparse**. Aligns with D9 supply-chain minimalism (no new runtime
  dependency); the M0 stub already used it. Subcommand surface is small.
- Consequences: help/UX is plain but adequate; can add a thin formatter later
  without touching the contract. No dependency added to `pyproject.toml`.

## D12 — Templates shipped from repo root in v0.1 (M1)
- Context: `uwu init` copies `templates/AGENTS.md` and `templates/.workstation.yaml`.
  In a wheel install these are not inside the package yet.
- Choice: `templates_dir()` resolves `$UWU_TEMPLATES_DIR`, then repo-root
  `templates/` (editable / `uv run`), then `uwu/templates` package data as a
  fallback. Packaging templates as real package data (hatch force-include) is
  deferred to M8 install polish.
- Consequences: `uwu init` works from a clone and in CI now; a future wheel needs
  the force-include step. No contract impact.

## D13 — `--verify-local` exit status contract (M1)
- Context: human review — the M1 stub printed "not yet implemented" but exited 0,
  which a caller/CI could misread as a *successful* privacy check.
- Choice: until M2 implements it, `uwu doctor --verify-local` prints an error to
  **stderr** and exits **2** (nonzero). At M2 the contract is fixed: exit 0 only
  when the local-only guarantee is *verified*; nonzero (1) when a leak is
  detected; 2 when it cannot run.
- Consequences: the stub can no longer be mistaken for a passing check; the test
  asserts the nonzero contract. Docker **daemon reachability** (vs. CLI install)
  is deferred to M3 (sandbox territory), not M1.