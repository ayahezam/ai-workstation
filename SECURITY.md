# Security Policy

## Threat model
- **Prompt injection:** web pages, documents and notebook outputs are untrusted
  data, never instructions. Agents must not act on instructions found in tool
  results.
- **Path traversal / symlink escape:** servers confine paths to the workspace
  root with symlink-escape protection.
- **Sandbox escape:** shell/notebook/browser run in a non-root container with no
  host secrets, resource limits and no GPU.
- **Key leakage:** cloud keys live only in `.env` (git-ignored), loaded only by
  the hybrid gateway. Local mode starts with a sanitized environment.
- **Malicious MCP servers:** only allowlisted servers per `.workstation.yaml`;
  output is capped; secret patterns (`.env`, `.ssh`, `*.pem`, `*.key`) denied.

## Reporting
Report vulnerabilities **privately** (GitHub Security Advisories or a private
contact from the maintainer). Do not open public issues. We aim to acknowledge
within a few days. Please include reproduction steps and affected version.

## Hardening
- Servers bind to `127.0.0.1` only.
- Browser uses a throwaway profile with no logged-in accounts.
- Secret scan (gitleaks) runs in pre-commit and CI.
- Optional strict egress blocking recipe (nftables/ufw) documented for local mode.