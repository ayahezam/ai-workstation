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

## D8 — Gateway software: llama-swap selected (M2)
- Context: M1 deferred this choice (D8). Human note: LiteLLM was compromised in March and again on
  21 Oct 2026. Supply-chain risk is a first-class criterion.
- Options:
  1. **LiteLLM** (BerriAI) — Python/Rust, 64k stars, 284 maintainers, weekly releases, 22 core deps
     + 92 optional, OpenSSF 5.7/10, bus factor 3. **Compromised twice in 2026** (Mar: Trivy dep
     in CI published v1.82.7/v1.82.8 with credential stealer; Oct 21: org owner GitHub token leaked
     via internal service, attacker bypassed branch protection, built/signed v1.107.0 from fork).
     Post-Oct hardening: Trusted Publishing, cosign signing, immutable tags, but attacker was org
     owner so pipeline controls couldn't stop it. LTS line (1.108) piloted Nov 2026.
  2. **llama-swap** (mostlygeek) — Go, 6.4k stars, 1 primary maintainer (+9 contributors), ~3.5 day
     release cadence, **zero runtime dependencies** (single binary), MIT license. No supply-chain
     incidents reported. Config: one YAML, models as `cmd` + `${PORT}`, aliases via `aliases: []`,
     peers for cloud providers (OpenRouter, Gemini, Groq), API keys via env. OpenAI-compatible
     `/v1/chat/completions`, `/v1/embeddings`, `/v1/models`. Web UI at `/ui`. Runs in container
     easily.
  3. **Thin custom router** — Python/Go, ~200-500 LOC, stdlib only, routes aliases to Ollama/
     llama.cpp/ cloud via httpx. Full control, zero supply-chain surface, but we own all bugs,
     no model-swapping/TTL/health-checks/peers/UI, must implement context-length enforcement,
     tool-call streaming, alias resolution ourselves.
- Choice: **llama-swap**.
- Evidence:
  - LiteLLM Mar 2026: https://docs.litellm.ai/blog/security-update-march-2026 (v1.82.7/1.82.8
    malicious, Trivy dep compromise)
  - LiteLLM Oct 21 2026: https://docs.litellm.ai/blog/security-incident-oct-21-2026 (v1.107.0
    malicious, org owner token leak, pipeline subverted)
  - LiteLLM post-Oct changes: https://docs.litellm.ai/blog/security-changes-after-oct-21-2026
  - llama-swap repo: https://github.com/mostlygeek/llama-swap (Go, zero deps, 6.4k stars)
  - llama-swap releases: ~3.5 day cadence, v277 Nov 27 2026 (security fix for CSRF)
  - llama-swap config: aliases, peers (cloud), API keys from env, OpenAI-compatible endpoints
  - llama-swap Docker: unified image with llama-server, CUDA/Vulkan variants
- Consequences:
  - Gateway runs llama-swap in hardened container (D7): host networking, read-only rootfs,
    non-root, mounts only generated config + keys.
  - Generated config in `gateway/generated/config.yaml` (git-ignored) from active mode+hardware
    profiles.
  - Providers (Gemini, Groq) configured as `peers` in llama-swap config; keys via `${env.KEY}`.
  - `uwu mode local|hybrid` regenerates config + restarts container.
  - `uwu gateway start|stop|status` manages the container.
  - `uwu models list|suggest|pull|bench` works with llama-swap's model management.
  - Context-length test + tool-call bench via llama-swap's OpenAI-compatible API.
  - Pin llama-swap version by SHA in `MODULES.md`; release-age cooldown (14 days) applies.
  - Record version in `MODULES.md` with date.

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

## D14 — Sandbox/MCP containers run as host UID:GID (M3)
- Context: CI `integration` job failed `test_sandbox_run_with_allow_write`
  (`assert 1 == 0`). `run_sandbox` pre-creates the `allow_write` file on the host
  (`src.touch()`), then runs the container with a hardcoded `--user 1000:1000`.
  On the GitHub runner the file is owned by uid/gid 1001 (mode 0644), so uid 1000
  is neither owner nor group and `open(path, 'w')` raises `PermissionError`
  (exit 1). Passed locally only because the author's host uid is 1000.
- Options: (a) run as host UID:GID, fallback 1000:1000 if root; (b) keep
  1000:1000 and `chmod 0666` the allow_write file.
- Choice: **(a) host UID:GID** via `container_user()` in `sandbox.py`, used by
  both `sandbox.run_sandbox` and `mcp.mcp_start`. Chosen over (b) to avoid a
  world-writable file; bind-mounted host files stay writable by their owner on
  any host (CI 1001, dev 1000).
- Consequences: all other hardening unchanged (`--read-only`, `--cap-drop ALL`,
  `no-new-privileges`, `--network none`, resource limits, tmpfs); C5 "non-root"
  holds for the normal non-root host. Root host (uid 0) falls back to 1000:1000
  (a root-owned allow_write file would then be unwritable — out of scope, project
  targets non-root Linux). `gateway.py` keeps `1000:1000` (read-only config
  mount, no host writes). No contract version bump (additive, C5 unchanged).

## D15 — M3 security-review fixes (M3)
- Context: M3 security review flagged three HIGH issues before approval:
  1. `workspace_root` from `.workstation.yaml` was not confined to the project,
     so `allow_write` could mount paths outside it (sandbox.py `_resolve_workspace_root`).
  2. MCP `env` values were persisted in plaintext in tracked `.workstation.yaml`
     (mcp.py `mcp_add`).
  3. `host`/`bridge` networking could be selected with no C5 T3 approval gate
     (sandbox.py `run_sandbox`, mcp.py `mcp_start`).
- Choice:
  1. `resolve_workspace_root()` (public, in sandbox.py) clamps the resolved
     workspace_root within `project_root`; escapes fall back to `project_root`.
     mcp.py reuses it (duplicate removed).
  2. `mcp_add` stores only env variable **names**; values are resolved at start
     from `project_root/.env` then the host env (`_resolve_env`/`_load_env_file`).
     Legacy dict configs are accepted but their values ignored.
  3. `run_sandbox`/`mcp_start` take `approve_network: bool = False`; host/bridge
     without it returns an error naming C5 T3. CLI exposes `--approve-network`.
- Consequences: allow_write cannot escape the project; no secrets in tracked
  config; network escalation is explicit. New tests cover all three (workspace
  confinement, env-not-persisted, network gate) plus `.env` resolution. C5/C2
  unchanged (fixes enforce them); no contract version bump.
- Follow-up: clarified `uwu mcp add --env` help (NAMES only; values resolved
  from `.env`/host env at start) and added a symlink-escape test
  (`test_sandbox_symlink_escape`).

## D16 — M3 feature completion: C2 servers, C4 evidence, output cap (M3)
- Context: reviewer found M3 acceptance unmet — no workspace/shell servers,
  no shared evidence, no output cap, no manifest schema, no Dockerfile/Compose,
  no kilo docs; and a second pass found evidence steps not matching
  `evidence-1.json` (`n`/`type`), the prior cap counting characters (not bytes)
  with the marker beyond the cap and
  no full-log path, servers not recording evidence, and stale docs.
- Choice:
  - `schemas/manifest-1.json` (C2) + `mcp/workspace`, `mcp/shell` servers
    (FastMCP/stdio, `manifest.yaml`, denied filenames, path+symlink confinement,
    secret-pattern deny, `shell.run` via `run_sandbox`).
  - `src/uwu/evidence/` (C4): `start_run`/`record_step` write schema-valid steps
    (`n`, `type`, `text`, `verified`, `log`); `cap_output` caps to `cap` **bytes**
    and saves the full output to `runs/<id>/logs/<name>.log` with the real path
    in the marker; `run_sandbox(..., run_id=...)` uses it.
  - Both servers call the evidence recorder; `mcp` pinned to 2.3.0 (dev extra).
  - `sandbox/Dockerfile` + `compose.yaml` (non-root, read-only, caps, no GPU,
    net none); `docs/clients/kilo.md`.
- Consequences: M3 acceptance items now exist; C2/C4/C5 enforced (no contract
  version bump — these are the M3 deliverables). Tests cover denied filenames,
  traversal, symlink escape, output cap + full-log path, workspace/shell tool
  behavior, and evidence-vs-schema validation. Local root session still fails
  the two allow_write integration tests per D14; CI (non-root) passes.
- Follow-up: cap is byte-based and full output is always saved under `runs/`
  (plain sandbox runs auto-create a run); workspace server denies secret content
  (private keys, AKIA/AIza/sk-, API-key patterns), not just filenames. G1 (run
  from Kilo) is a manual author step, not CI-verifiable.

## D17 — C1 alias mapping, loopback listen, proxy base (M2 acceptance)
- Context: C1 requires clients to use **aliases only** (`fast`, `coder`, `heavy`,
  `embed`, `vision`, `smart`), but the generated llama-swap config listed Ollama
  tags under a peer with **no alias mapping**, so aliases did not resolve. While
  wiring the real acceptance, three more latent config bugs surfaced (the gateway
  had never been run end-to-end):
  1. llama-swap has **no top-level `aliases:` map** — `aliases` is a per-model
     list, and a proxy-only local model fails at load with `empty command`.
  2. `listen:` is **not a config key** — the address is a CLI flag (`-listen`);
     the template's `listen:` was silently ignored and the server bound `:8080`
     (all hosts).
  3. A peer's `proxy` must be the **base URL without `/v1`** — llama-swap appends
     the request path, so `.../v1` double-prefixed and 404'd.
- Options: (a) top-level `aliases:` map (invalid key); (b) per-model `aliases`
  under local `models:` (needs a `cmd`; proxy-only is rejected at runtime);
  (c) `selectors` (virtual model IDs) pinned to peer models.
- Choice: **(c) selectors** — each C1 alias is a `selector` (`strategy: pin`)
  targeting `ollama/<ollama_tag>`. Peer `proxy` = `http://127.0.0.1:11434` (no
  `/v1`). Listen passed as `-listen 127.0.0.1:4000` (loopback only). The CPU
  image is used for **all** tiers because llama-swap only *proxies* (Ollama does
  GPU inference); this avoids a multi-GB CUDA pull and keeps `--gpus` off (tighter
  isolation). Local mode passes **no** provider key env vars (only non-empty
  values are forwarded).
- Consequences: aliases resolve through llama-swap; endpoint is loopback-only;
  `verify_local` fixed (the `ss` local address is field 3, not 4; the broken
  `/config` effective-config check was removed — llama-swap exposes no such
  endpoint). New integration test routes an alias through a real
  `llama-swap:cpu` container. No contract version bump (corrective/additive to
  C1). Note: the floating `:cpu` tag is currently **v278 (2026-11-30)** though
  `MODULES.md` lists v277 — pin by SHA recommended (D9).

## D18 — Bench gateway URL per-call + real M2 acceptance (M2)
- Context: `bench.py` captured `GATEWAY_URL` at **import**, so tests that set
  `UWU_GATEWAY_URL` after import were ignored — the bench hit `127.0.0.1:4000`
  (no gateway), `success=False`, and the tests still passed because they only
  asserted `"success in result"`.
- Choice: `_gateway_url()` reads the env **per call**; `BenchResult` exposes the
  parsed `tool_call`; the two bench tests assert `success is True`, `tokens > 0`,
  and (tool-call) a `get_weather` call with a `location` argument. Bench timeouts
  raised to 300 s (CPU inference is slower than the GPU the bench was tuned for).
- Real acceptance (author machine, local `vram-6`, `fast` → `qwen3:4b` via real
  Ollama through the gateway): context **3303 tokens**, tool-call
  `get_weather`/`Tokyo` **510 tokens**, `uwu doctor --verify-local` **VERIFIED**.
  Artifact: `evals/results/m2-acceptance-2026-12-05.json` (git-ignored store).
- Consequences: the bench tests are now meaningful (a dead endpoint yields
  `success=False`); **M2 accepted**. Note: Ollama's runner bootstrap discovery
  reported **0 GPU devices** on this host (CPU inference, ~175 s context); this is
  an Ollama/env issue, unrelated to Orion.

## D19 — Notebook kernel execution in sandbox (M4)
- Context: M4 requires `mcp/notebook` server with kernel execution. The kernel
  must run inside the same hardened sandbox as `mcp/shell` (C5: non-root,
  read-only rootfs, no caps, no network, resource limits).
- Options:
  1. Run kernel on host, communicate via Unix socket — breaks isolation.
  2. Run kernel in a separate long-lived container — complex lifecycle management.
  3. Run kernel ephemerally per-cell via `jupyter_client` inside the existing
     `run_sandbox` infrastructure — reuses hardening, simple, matches M3 pattern.
- Choice: **(3) ephemeral per-cell execution via `jupyter_client` in `run_sandbox`**.
  The notebook file is bind-mounted via `allow_write`, kernel starts, executes
  one cell, captures iopub messages for outputs, writes updated notebook back,
  shuts down. Uses `KernelManager` + `BlockingKernelClient` with `get_iopub_msg`
  and `_recv_reply` (D19a: `get_shell_msg` API changed in jupyter-client 8.x,
  `_recv_reply` used instead).
- Consequences:
  - Same sandbox hardening as `mcp/shell` (D14, D15).
  - Notebook file updated in-place with outputs after each execution.
  - Base64 images from `display_data`/`execute_result` outputs decoded and saved
    to `runs/<id>/screenshots/` via `record_screenshot`.
  - `sandbox/Dockerfile` updated with `nbformat`, `jupyter-client`, `ipykernel`.
  - Custom image `uwu-sandbox:latest` used for Python (replaces `python:3.12-slim`).

## D19a — jupyter-client 8.x API compatibility (M4)
- Context: `BlockingKernelClient.get_shell_msg(msg_id, timeout=30)` raises
  `TypeError: ZMQSocketChannel.get_msg() got multiple values for argument 'timeout'`
  in jupyter-client 8.10.0. The method signature changed to only accept `timeout`
  as keyword-only, but the blocking wrapper passes positional args.
- Options:
  1. Pin jupyter-client < 8.0 — blocks updates.
  2. Use `_recv_reply(msg_id, timeout=30, channel='shell')` internal method —
     works correctly, used by `execute(reply=True)` internally.
  3. Collect shell reply from iopub `status: idle` only — loses error details.
- Choice: **(2) use `_recv_reply`** — it's the intended internal API for waiting
  on a specific reply, works with current version, and `execute(reply=True)` uses
  it under the hood.
- Consequences: relies on private method `_recv_reply`; may need update if
  jupyter-client changes internals. Acceptable for v0.1; monitor for breaking
  changes.

## D20 — `uwu_evidence` full: screenshots, claims, models_used (M4)
- Context: M4 requires "full" `uwu_evidence` per C4: screenshot recording,
  claims, models_used, schema-valid steps (`schemas/evidence-1.json`).
- Choice: Extended `src/uwu/evidence/__init__.py`:
  - `record_step` now accepts `step_type` ("command", "screenshot", "tool", "note")
    matching schema's step type enum.
  - `record_screenshot(file, caption, verified)` for screenshot steps.
  - `add_claim(text, evidence_paths)` for claims array.
  - `add_models_used(models)` for models_used array (deduplicated).
  - `start_run` accepts optional `models_used` initial list.
- Consequences: All step types schema-valid; notebook server records screenshots
  from cell outputs; claims can reference logs/screenshots; models_used tracked
  per run. No contract version bump (additive within C4/1).

## D21 — G2 golden task fixture (M4)
- Context: M4 acceptance is G2 — "a notebook with a preprocessing inconsistency
  and a runtime error: fix both and explain".
- **Initial choice (flawed):** Created `evals/golden/g2.ipynb` with bugs that didn't
  actually manifest as errors (pandas `mean(skipna=True)` default skips NaN; float
  division by zero returns `inf`, not exception).
- **Fixed choice (this commit):** Rewrote `evals/golden/g2.ipynb` with real bugs:
  1. Preprocessing inconsistency: `clean_data` uses `mean(skipna=False)` which
     returns NaN when NaN present, so `fillna(NaN)` does nothing. Inconsistent
     strategy + broken fill.
  2. Runtime error: Scalar floor division `//` in loop raises `ZeroDivisionError`
     when `quantity` is 0 (product C) or NaN→0 (product E).
- Fixed version `evals/golden/g2_fixed.ipynb` demonstrates correct fixes:
  1. Consistent median-based filling for numeric columns (`skipna=True` default).
  2. `np.where(quantity > 0, price/quantity, np.nan)` guards division.
- Consequences: G2 fixture now has verifiable bugs; can be run via `mcp/notebook`
  tools to demonstrate fix-and-explain workflow.

(End of file - total 420 lines)

## D22 — Notebook kernel persistence across cells (M4 fix)
- Context: Initial M4 implementation started a fresh kernel per cell (via
  `run_sandbox` per cell), so variables/imports from earlier cells were lost.
  G2 acceptance requires kernel state persistence (later cells depend on earlier
  cells' `df`, `df_clean`).
- Options:
  1. Long-running container with persistent kernel — complex lifecycle, network
     exposure for kernel communication.
  2. Execute all previous cells in a single kernel session per `run_cell` call —
     reuses existing `run_sandbox` infrastructure, simple, maintains isolation.
- Choice: **(2) Execute cells 0..N in single kernel session when running cell N**.
  `_run_notebook_cells_in_sandbox` runs a list of cell indices in one kernel
  inside the sandbox container; notebook file updated with outputs after each
  cell. `run_cell(N)` passes all code cell indices ≤ N; `run_all` passes all
  code cell indices.
- Consequences:
  - Kernel state (variables, imports, function definitions) preserved across
    `run_cell` calls within the same notebook.
  - G2 fixture works: cell 2 uses `df` from cell 1; cell 3 uses `df_clean` from
    cell 2.
  - Slightly slower per-cell (re-executes earlier cells) but acceptable for
    v0.1; can optimize with true persistent kernel later.
  - Same sandbox hardening maintained (ephemeral container per execution batch).

## D23 — Browser server design: headless Playwright by default (M6)
- Context: M6 requires browser automation (open/snapshot/click/type/screenshot/close)
  that is Wayland-safe and never touches the host desktop, with Playwright, an
  accessibility snapshot first, a domain allowlist, and a throwaway profile.
- Options:
  1. Headed browser via Xvfb + VNC inside a container (plan default).
  2. Headless Playwright Chromium locally by default, optional headed mode
     (UWU_BROWSER_HEADLESS=false) requiring a display such as Xvfb in a
     container.
- Choice: **(2)**. The server launches Chromium headless by default
  (UWU_BROWSER_HEADLESS=true): no display needed, Wayland-safe, no host
  desktop, testable in CI without Docker or Xvfb. Set UWU_BROWSER_HEADLESS=false
  for headed mode (requires Xvfb, e.g. inside a container). The server is
  container-friendly (entrypoint `python -m mcp.browser.server`).
- Consequences:
  - Accessibility via `page.aria_snapshot()` (Playwright Python API) captured on
    every `open` and via the `snapshot` tool.
  - Throwaway profile: each session is a fresh incognito browser context
    (accept_downloads=False, no storage persisted); `close` releases resources.
  - Domain allowlist (UWU_BROWSER_ALLOWED_DOMAINS, default localhost/127.0.0.1);
    only http/https URLs allowed.
  - Manifest tier T3 (network access); screenshots recorded as C4 evidence steps
    under runs/<id>/screenshots/.
  - Playwright 1.65.3 + Chromium headless shell (~126 MB) pinned via uv.lock;
    recorded in MODULES.md. No contract version bump (additive within C2/C4/C5).

## D24 — Reports server: read-only manifest, rejection rules, reportlab/python-docx (M7)
- Context: M7 requires `mcp/reports.build(run_id, format)` that reads only the
  manifest (no re-running tools, no model calls), rejects claims without
  evidence and screenshots without caption/verified flag, renders PDF via
  reportlab and DOCX via python-docx to `evals/results/<run_id>.<format>`.
- Options:
  1. Re-run the golden task to gather evidence — violates "read only manifest"
     constraint, needs browser/model access.
  2. Read manifest only, validate against evidence schema, render report —
     matches C2/C4 contracts.
- Choice: **(2)**. `reports.build` loads `runs/<run_id>/manifest.yaml`,
  validates against `schemas/evidence-1.json`, then applies report-specific
  rules: every claim needs ≥1 existing evidence path; every screenshot step
  needs `caption` and `verified: true`. Output rendered to
  `evals/results/<run_id>.{pdf,docx}`.
- Consequences:
  - `mcp/reports/server.py` + `mcp/reports/manifest.yaml` (tier T2, stdio,
    `reports.build` tool).
  - `uwu report build --run-id <id> --format {pdf,docx}` CLI subcommand.
  - `uwu eval run G4` runs the G4 browser task against the local test site,
    then builds both PDF + DOCX reports (G5 acceptance).
  - `tests/test_reports.py` covers validation rejections + report building.
  - `reportlab 5.1.3` + `python-docx 1.2.0` added to `reports` extra in
    `pyproject.toml`, recorded in `MODULES.md`.
  - No contract version bump (additive within C2/C4).

## D25 — M8 documentation and release metadata (M8)
- Context: M8 acceptance (PLAN §3) requires docs polish, clean-install quickstart, release notes, maintainers guide, desktop-gui stub, updated milestone tracking.
- Choice: documentation deliverables completed; version bumped to 0.1.0 in pyproject.toml and src/uwu/__init__.py; README status and golden-task range corrected; ARCHITECTURE/CONTRACTS updated to reflect container gateway.
- Consequences: M8 ready for review; tag v0.1.0 requires explicit human approval (AGENTS.md).
