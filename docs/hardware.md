# Hardware tiers and VRAM trade-offs

Tiers: `vram-6`, `vram-12`, `vram-24`, `cpu-only` (profiles/hardware/).
- 6 GB: one resident chat model, embeddings on CPU, short contexts.
- 12/24 GB: larger models / longer contexts.
- cpu-only: no GPU; embeddings on CPU.

Trade-offs documented per profile. Context length set per alias; verify near limit.
