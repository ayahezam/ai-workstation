# CONTRACTS

The five contracts are fixed. Within a major version, changes are **additive
only**. A breaking change means a new major version (`C1/2`, …) **plus** an
adapter in `adapters/`. Never bend a contract to fit one tool.

Status: **v0.1.0 (M8).** Each contract is implemented (C1 M2, C2 M3, C3 M1, C4 M1/M4, C5 M3).
C1 at M2, C2 at M3, C3 at M1, C4 at M1/M4, C5 at M3.

---

## C1 — Model API (gateway) `C1/1`
Endpoint `http://127.0.0.1:4000/v1` (port configurable):
`/v1/chat/completions` (streaming + `tools`) and `/v1/embeddings`.
Clients request **aliases only**: `fast`, `coder`, `heavy`, `embed`, `vision`,
`smart`. Undefined alias → clear error naming the active profile and how to
enable it. Config generated into `gateway/generated/` (never hand-edited).
Gateway runs in a hardened container (`uwu gateway start`). Backends: Ollama (default),
llama.cpp (optional), cloud (hybrid only). Context length set per alias and
verified by a test near the limit.
- Schema: `schemas/profile-1.json` (profile side). Full spec: M2.

## C2 — Tool API (MCP servers) `C2/1`
Each server is a Python package under `mcp/<name>/` using the official MCP
Python SDK (verify current package). Stdio transport. `manifest.yaml` declares
tools, permission tier, output cap. Tool names `domain.verb`; output capped
(default 8 KB) with truncation marker + full-log path under `runs/`; paths
confined to workspace root (symlink-escape protection); no `shell=True`;
secret patterns denied. Shared `uwu_evidence` records steps.
- Servers: workspace, shell, notebook, knowledge, browser, reports, desktop(stub).
- Full spec + manifest schema: M3.

## C3 — Instruction layer `C3/1`
`AGENTS.md` (repo) + `templates/AGENTS.md` (user projects).
`.workstation.yaml` per user project, schema `schemas/workstation-yaml-1.json`:
`cloud: never|ask|allowed`, `allowed_domains`, `workspace_root`, `tools`
(allowlist per agent role).
- Schema: M1.

## C4 — Evidence format `C4/1`
`schemas/evidence-1.json` + human spec here. Run = `runs/<run_id>/` with
`manifest.yaml`, `screenshots/`, `logs/`. Report builder **rejects any claim
without evidence** and any screenshot without a caption.
- Schema: M1. Builder: M7.

## C5 — Isolation and permission tiers `C5/1`
T0 read (auto) · T1 write git-tracked (auto) · T2 run in sandbox (auto) ·
T3 sandbox network / new browser domains (ask, growing allowlist) ·
T4 host anything (manual only). Sandbox: Docker Compose, non-root, workspace
volume, no host secrets, resource limits, no GPU.
- Enforcement + security tests: M3.

---

## Change rules
1. Additive change within a major: allowed, note in `DECISIONS.md`.
2. Breaking change: new major version + adapter in `adapters/` + `DECISIONS.md`
   entry + version bump. Never silently.
3. Every contract has a JSON schema where it carries structured data; validate
   in CI.