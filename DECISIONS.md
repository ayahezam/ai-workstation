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

## D4 — Cloud providers for hybrid mode (M0)
- Context: §16 Q5, §6. Free-tier providers, privacy.
- Choice: **Gemini** (primary) + **Groq** (secondary) wired directly through
  LiteLLM at M2. **OpenRouter** optional adapter later. Provider config modular
  in `gateway/providers.yaml`; keys only in `.env`.
- Consequences: free-tier inputs may be used for training — docs must warn;
  cloud escalation only for projects whose `.workstation.yaml` allows it.
  LiteLLM-vs-llama-swap evaluation still due at M2 (this only fixes providers).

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