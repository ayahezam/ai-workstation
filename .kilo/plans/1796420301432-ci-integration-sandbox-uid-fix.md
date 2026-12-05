# Plan: Fix red CI integration job (sandbox allow_write uid mismatch)

## Context / root cause (verified)

CI is red on `main` since the M3 commit. Only the `integration` job fails, on a
single test:

- `tests/test_sandbox.py::test_sandbox_run_with_allow_write` → `assert 1 == 0`
  (run `47429511460`, step `pytest (integration)`).

Cause is a uid mismatch on the bind-mounted file, not CI config (the earlier
`services: docker` fix already landed):

1. `src/uwu/sandbox.py:160-163` pre-creates the `allow_write` file on the host
   with `src.touch()`. On the GitHub runner that file is owned by the `runner`
   user (uid/gid **1001**), mode `0644`.
2. The container runs with a hardcoded `--user 1000:1000`
   (`src/uwu/sandbox.py:123-124`).
3. Inside the container uid 1000 is neither owner nor group of the file, so
   `open(path, 'w')` raises `PermissionError` → Python exits `1`.

It passes on the author machine only because the host user is uid 1000, which
matches the container. The identical pattern exists in
`src/uwu/mcp.py:183-184,210-222` (latent; its test never uses `allow_write`, so
it is green today).

## Decision (log as DECISIONS.md D14)

Run sandbox/MCP containers as the **host UID:GID** instead of a hardcoded
`1000:1000`, falling back to `1000:1000` when the host is root. This makes
bind-mounted host files writable by their owner on any host (CI 1001, dev 1000)
while keeping all other hardening intact: `--read-only`, `--cap-drop ALL`,
`--security-opt no-new-privileges:true`, `--network none`, resource limits,
tmpfs. C5 "non-root" is preserved for the normal (non-root host) case; no
contract change, no world-writable files.

Rejected alternative: keep `1000:1000` and `chmod 0666` the allow_write file
(works, but introduces a world-writable file).

## Tasks (ordered)

1. `src/uwu/sandbox.py`: add a module-level helper
   ```python
   def container_user() -> str:
       uid = getattr(os, "getuid", lambda: 1000)()
       gid = getattr(os, "getgid", lambda: 1000)()
       if uid == 0:
           uid, gid = 1000, 1000
       return f"{uid}:{gid}"
   ```
   (`os` is already imported at `sandbox.py:5`.)
2. `src/uwu/sandbox.py:123-124`: replace `"--user", "1000:1000"` with
   `"--user", container_user()`.
3. `src/uwu/mcp.py`: import the helper (`from uwu.sandbox import container_user`)
   and replace `"--user", "1000:1000"` at `mcp.py:183-184` with
   `"--user", container_user()`. Same pattern, prevents an identical future
   failure for MCP `allow_write`.
4. Leave `src/uwu/gateway.py:194-195` unchanged — the gateway container mounts
   only the generated config read-only and writes no host files, so the hardcoded
   `1000:1000` is fine there. Note this explicitly in the commit/DECISIONS entry.
5. `DECISIONS.md`: add **D14** (context, options, choice = host uid, consequences)
   per the file's format.
6. `PROGRESS.md`: record the fix under Done / clear the CI blocker.
7. Commit with a conventional `fix:` message (e.g.
   `fix: run sandbox/mcp containers as host uid so allow_write mounts are writable`)
   and push to `origin/main`. Do not amend or force-push.

## Validation

- `make check` (ruff check + ruff format --check + unit pytest) — must be clean.
- `env -u PYTHONPATH uv run pytest -m integration tests/test_sandbox.py tests/test_mcp.py -v`
  locally (passes; local uid 1000 is a no-op for the new code path).
- `uv run python -m tests.validate_schemas` — still OK.
- Push, then confirm the `integration` job is green:
  `gh run list --limit 5` and `gh run view <id>` (only `integration` was red).
- Note: the local host uid is 1000, so the original failure cannot be reproduced
  locally; **CI is the validator** for this fix.

## Risks / notes

- Root host (uid 0) falls back to `1000:1000`; a root-owned allow_write file
  would then still be unwritable. Out of scope (project targets non-root Linux
  dev machines; CI runner is non-root 1001). Document in D14.
- `mcp.py` change is not covered by a current test (no `allow_write` MCP test);
  it is the same code path and low risk. Optional follow-up: add an MCP
  `allow_write` integration test.
- No CI YAML change needed (the `services: docker` fix is already in place).

## Out of scope

- `.github/workflows/ci.yml` edits.
- `gateway.py` user change.
- New MCP allow_write test (optional follow-up).