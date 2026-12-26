# Hardware tiers and VRAM trade-offs

Tiers: `vram-6`, `vram-12`, `vram-24`, `cpu-only` (`profiles/hardware/`).
Each tier defines resident aliases (`fast`, `coder`, `heavy`, `embed`, `vision`
and, on `vram-12`, `smart`) with model, Ollama tag, context length, and
`num_gpu`. Embeddings always run on CPU (`num_gpu: 0`); chat models run on GPU
(`num_gpu: 99`) unless the tier is `cpu-only`.

## vram-6 (6 GB VRAM)
- One resident chat model at a time; embeddings on CPU; short contexts.
- Aliases: `fast` qwen3:4b (ctx 4096), `coder` qwen2.5-coder:7b (ctx 4096),
  `heavy` qwen2.5:7b (ctx 4096), `embed` bge-m3 CPU (ctx 8192),
  `vision` llava-phi3:mini (ctx 2048).
- Trade-off: 7B models fit but leave little headroom; long contexts or large
  prompts push VRAM over the limit. Keep context ≤ 4096 and one agent's tool
  list short (~8–10 tools) to avoid malformed calls under pressure.
- Best for: light coding/chat on a 6 GB card (e.g. RTX 3060 12 GB actually has
  12 GB, so this tier targets true 6 GB cards).

## vram-12 (12 GB VRAM)
- Larger models and longer contexts than vram-6; embeddings still on CPU.
- Aliases: `fast` qwen3:8b (ctx 8192), `coder` qwen2.5-coder:14b (ctx 8192),
  `heavy` qwen2.5:14b (ctx 8192), `smart` deepseek-r1:14b (ctx 8192),
  `embed` bge-m3 CPU (ctx 8192), `vision` llava:7b (ctx 4096).
- Trade-off: 14B models fit with room for context; `smart` (reasoning) model
  consumes more VRAM at generation time, so pair with shorter context or fewer
  concurrent residents.
- Best for: everyday coding agent work on consumer cards (RTX 3060 12 GB,
  4060 Ti 16 GB).

## vram-24 (24 GB VRAM)
- Largest local models; longest contexts; multiple residents possible.
- Aliases follow vram-12 but with higher context headroom and room for
  vision + chat resident together.
- Trade-off: still one heavy reasoning model at a time is safest; very long
  contexts (beyond 8192–16384) increase VRAM linearly and can trigger swapping
  to system RAM, slowing tokens/sec sharply.
- Best for: heavy coding, long-context repo understanding, vision + chat.

## cpu-only (0 GB VRAM)
- No GPU; everything runs on CPU including embeddings and chat models.
- Aliases use `num_gpu: 0`; contexts capped at 4096 (chat) / 8192 (embed).
- Trade-off: slowest tokens/sec; usable for smoke tests, CI, and machines
  without a GPU, but not comfortable for interactive agent work.
- Best for: CI without GPU, machines with no GPU, verifying local-only mode
  (`uwu doctor --verify-local`).

## Context length
Set context per alias in the hardware profile; verify near the limit. Longer
context improves repo understanding but costs VRAM linearly and increases
time-to-first-token. Benchmark with `uwu models bench` before committing an
alias.

## VRAM exhaustion
See `docs/troubleshooting.md` ("VRAM exhaustion") for symptoms and fixes.
