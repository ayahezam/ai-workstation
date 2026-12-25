# MODULES

One row per module: implementation, contracts spoken, license, last release,
maintainers, fallback, last verified date, risk.

| Module | Implementation | Contracts | License | Last release | Maintainers | Fallback | Last verified | Risk |
|--------|----------------|-----------|---------|--------------|-------------|----------|---------------|------|
| CLI `uwu` | Python (hatchling), `src/uwu/` | C1,C3,C4 | Apache-2.0 | — | Orion | — | 2026-12-02 | low |
| Gateway | llama-swap (Go, v277+) | C1 | MIT | v277 (2026-11-27) | mostlygeek (primary) + 9 contributors | LiteLLM | 2026-12-02 | low (zero deps, no incidents) |
| workspace server | Python MCP SDK 2.3.0 | C2,C4 | Apache-2.0 | 2.3.0 (2026-12-05) | Orion | — | 2026-12-05 | low |
| shell server | Python MCP SDK 2.3.0 | C2,C4,C5 | Apache-2.0 | 2.3.0 (2026-12-05) | Orion | — | 2026-12-05 | med (sandbox escape) |
| notebook server | nbformat + jupyter_client | C2,C4 | Apache-2.0 | — | Orion | — | — | med |
| knowledge server | SQLite + embeddings | C2,C4 | Apache-2.0 | — | Orion | — | — | med |
| browser server | Playwright 1.65.3 + Chromium headless | C2,C4,C5 | Apache-2.0 | 1.65.3 (2026-12-01) | Orion | — | 2026-12-17 | med |
| reports server | reportlab + python-docx | C2,C4 | Apache-2.0 | reportlab 5.1.3, python-docx 1.2.0 | Orion | — | 2026-12-25 | low |
| desktop server | stub (M9 design only) | C2 | Apache-2.0 | — | Orion | — | — | low |
| `uwu_evidence` | Python shared lib | C4 | Apache-2.0 | — | Orion | — | 2026-12-05 | low |
| gitleaks | secret scan (pre-commit+CI) | — | MIT | v8.30.1 (2026-03-21) | gitleaks org | TruffleHog | 2026-12-02 | **feature-complete, security patches only; review successor (Betterleaks)** |
| ruff | lint/format | — | MIT | 0.17.6 | astral | — | 2026-12-02 | low |
| uv | env/package mgr | — | Apache-2.0/MIT | 0.13.9 | astral | pipx | 2026-12-02 | low |
| pyyaml | YAML parse (config/profiles) | — | MIT | 6.0.4 | pyyaml devs | ruamel.yaml | 2026-12-02 | low |
| jsonschema | schema validation (CI+runtime) | C1,C3,C4 | MIT | 4.26.0 | python-jsonschema | — | 2026-12-02 | low |
| mcp (SDK) | Python MCP SDK (stdio/FastMCP) | C2 | MIT | 2.3.0 (2026-12-05) | modelcontextprotocol | — | 2026-12-05 | low |

Replacement protocol: install beside the incumbent, run golden tasks, switch,
keep the old one two weeks, update this table. See `docs/adding-a-module.md`.