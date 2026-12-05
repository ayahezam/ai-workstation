# Plan: Close M2 acceptance gaps (benchmark tests + real-machine checks)

## Findings (verified)
- `tests/test_gateway.py:206-232` — `test_models_bench_context` and
  `test_models_bench_tool_call` only assert `"success" in result` / `"latency_ms" in
  result`; they never assert `result["success"] is True`. A failing bench passes.
- **A (new, root cause the tests are misleading):** `src/uwu/models/bench.py:32`
  captures `GATEWAY_URL` at **import time**. The tests set
  `os.environ["UWU_GATEWAY_URL"]` *after* importing (test_gateway.py:213,228), so
  the override is ignored — the bench calls `http://127.0.0.1:4000/v1` (no gateway
  in CI), `_chat_completion` returns `success=False`, and the test still passes
  because it only checks key presence. The mock server started by the fixture is
  never actually contacted.
- **B (new, C1 gap):** `gateway/templates/llama-swap-config.yaml.j2` lists
  `target.ollama_tag` under `models:` and defines **no `aliases:` mapping**.
  Hardware profiles (e.g. `profiles/hardware/vram-6.yaml`) carry
  `aliases.fast/coder/heavy/embed/vision`, but clients per C1 must request
  **aliases only** (`fast`, `coder`, …). So "aliases answer through gateway" cannot
  work even against real Ollama — the generated config exposes tags, not aliases.
- No test routes an alias/model **through the gateway** (llama-swap container) to a
  backend. `test_mock_server_responses` hits the mock directly; `validate_config`
  only runs `-validate`. So "aliases answer through gateway" is unproven in CI.
- M2 acceptance (PLAN §3 M2): *aliases answer through gateway on real Ollama;
  context + tool-call bench run; `uwu doctor --verify-local` passes.* No recorded
  result exists for the real-Ollama context/tool-call bench.
- Author machine has Ollama (`/usr/local/bin/ollama`) + NVIDIA RTX 3060, so the
  real checks are runnable here.

## Tasks (ordered)
1. **Strengthen mock bench tests** (`tests/test_gateway.py`):
   - context: assert `result["success"] is True` and `result["tokens"] > 0`.
   - tool_call: assert `result["success"] is True` (valid `get_weather` call).
2. **CI end-to-end gateway routing test** (new, `@pytest.mark.integration`):
   - Start the in-test mock server on `127.0.0.1:<port>`.
   - Write a minimal llama-swap config (peer `proxy: http://127.0.0.1:<port>/v1`,
     one model, `listen: 127.0.0.1:<gwport>`).
   - `docker run -d --network host ghcr.io/mostlygeek/llama-swap:cpu -config ...`.
   - Poll `/v1/models`, then POST `/v1/chat/completions`; assert 200 + non-empty
     content + `usage.total_tokens > 0`. Tears down the container.
   - Proves model/alias routing through the gateway in CI (mock backend).
3. **Author-machine real acceptance** (Ollama + GPU present):
   - `uv run uwu mode --mode local --hardware vram-6` (or current), `uv run uwu
     gateway start`, wait for readiness.
   - Run `run_context_test(alias, ctx)` and `run_tool_call_bench(alias)` for an
     alias (e.g. `fast`) against real Ollama; capture JSON.
   - `uv run uwu doctor --verify-local` → expect pass.
   - Write results to `evals/results/m2-acceptance-<date>.json` and reference in
     `PROGRESS.md`. Only then mark M2 accepted.
4. **Docs**: `PROGRESS.md` M2 → accepted (with recorded evidence path) or
   explicitly "pending author run"; `DECISIONS.md` note if the acceptance method
   changes.

## Validation
- `make check`; `env -u PYTHONPATH uv run pytest -m integration`; CI green.
- Recorded bench artifact present under `evals/results/`.

## Risks / open points
- Real bench needs local Ollama models (e.g. `qwen3:4b`); first pull may be a
  large download (>2 GB) → ask before pulling per AGENTS.md.
- A small model may not emit a valid tool call → record the actual result
  (a failed tool-call bench is a valid finding, not a test failure).
- CI routing test adds a llama-swap container start to the integration job
  (image already pulled there).

## Decision needed
- Whether to run the real Ollama bench now (hardware is present; may download a
  model) and record it, or only strengthen tests + add the CI routing test and
  leave the real run to the author with exact commands.