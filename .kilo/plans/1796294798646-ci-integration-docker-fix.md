# Plan: Fix CI Integration Job for M3 Sandbox + MCP

## Summary of What Was Coded (M3 Complete)

### New Files
- `src/uwu/sandbox.py` — Ephemeral hardened containers for code execution (Python/Node/Bash)
  - `run_sandbox()` — runs code in Docker with hardening: read-only rootfs, non-root (1000:1000), `--security-opt no-new-privileges:true`, `--cap-drop ALL`, `--cpus`, `--memory`, tmpfs for /tmp and /var/run, network isolation (none/host/bridge), path traversal prevention
  - `get_sandbox_config()` — returns effective sandbox defaults from `.workstation.yaml`
- `src/uwu/mcp.py` — MCP server lifecycle management
  - `mcp_add()` / `mcp_remove()` / `mcp_list()` / `mcp_start()` / `mcp_stop()` / `mcp_logs()`
  - Servers stored in `.workstation.yaml` under `mcp.servers`
  - Starts servers in sandbox containers with same hardening as gateway
- `tests/test_sandbox.py` — 8 tests (config defaults, Python/Node/Bash run, env, allow_write, invalid lang, timeout, workspace escape)
- `tests/test_mcp.py` — 7 tests (add/remove/list/start/stop/logs, duplicate detection, persistence)
- `tests/conftest.py` — pytest fixtures: `isolate_active_profiles` (resets `profiles/.active` before/after each test), `mock_server_port`, `temp_workstation`

### Modified Files
- `schemas/workstation-yaml-1.json` — Added `sandbox` and `mcp` sections to schema
- `templates/.workstation.yaml` — Added sandbox/mcp defaults template
- `src/uwu/cli.py` — Wired `uwu sandbox` (run/config) and `uwu mcp` (add/remove/list/start/stop/logs) commands
- `gateway/templates/llama-swap-config.yaml.j2` — Made `apiKeys` conditional on hybrid mode (was always present, broke `llama-swap -validate` in local mode)
- `.github/workflows/ci.yml` — Split test job into `test` (unit, `-m "not integration"`) and `integration` (Docker-dependent, `-m "integration"`)

### Verified Locally
- `make check` → ruff clean, 58/58 pytest pass
- `validate_schemas` → OK (8 files)
- `uwu doctor --verify-local` → VERIFIED (when mode=local)
- `uwu sandbox run --lang python -c "print(1+1)"` → prints `2`
- `uwu mcp add myserver --cmd "python" --args "-m http.server 8080"` → stored, startable

## The Problem: CI Integration Job is Red

The integration job in `.github/workflows/ci.yml` fails on GitHub Actions because **there is no `services: docker` declaration**.

### Root Cause

The integration job runs Docker-dependent tests:
1. `test_gateway_validate_config()` calls `validate_config()` → `docker run ghcr.io/mostlygeek/llama-swap:cpu ...` (gateway.py:99-127)
2. `test_sandbox_*` tests call `run_sandbox()` → `docker run ...` (sandbox.py)
3. `test_mcp_start_stop_logs()` calls `mcp_start()` → `docker run ...` (mcp.py)
4. `test_verify_local_*` tests call `verify_local()` → `docker inspect ...` (doctor/core.py:234-237)

The `ubuntu-latest` GitHub Actions runner has Docker installed, but the Docker daemon is **not running** unless `services: docker` is declared in the workflow job. Without it, every `docker` command fails with `Cannot connect to the Docker daemon at unix:///var/run/docker.sock`.

### Additional Contributing Issues

1. **`ghcr.io/mostlygeek/llama-swap:cpu` pull can be slow** — `validate_config` has a 30s timeout; cold image pull may exceed it. The integration job pulls images but `docker run` may still need to re-pull or verify.
2. **Test isolation** — `test_gateway_validate_config` calls `generate_gateway_config("local", "vram-6")` which writes `gateway/generated/config.yaml` but doesn't reset `profiles/.active`. `test_verify_local_local_mode` sets `local` explicitly, `test_verify_local_hybrid_mode_fails` sets `hybrid` explicitly. The new `conftest.py` fixture resets profiles between tests, but this was added after the original push.
3. **`validate_config` calls `docker run` without `--network`** — may hit network issues in Actions if the daemon is running but the network isn't configured.

## Fix Required

Add `services: docker` to the integration job in `.github/workflows/ci.yml`:

```yaml
integration:
  runs-on: ubuntu-latest
  services:
    docker:
      image: docker:24-dind
      options: --privileged
  steps:
    ...
```

Also consider:
- Increasing `validate_config` timeout from 30s to 60s+ (gateway.py:120)
- Adding `docker` service healthcheck or retry logic for image pulls
- Ensuring the `integration` job runs after `lint` (no dependency needed, they're independent)

## Files to Modify

Only `.github/workflows/ci.yml` — add `services: docker` block to the `integration` job.

## Validation

After the fix:
- `make check` passes locally (ruff + pytest + format)
- `validate_schemas` passes
- `uwu sandbox run --lang python -c "print(1+1)"` prints `2`
- CI `integration` job turns green on GitHub Actions
