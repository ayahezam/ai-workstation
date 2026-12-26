# Troubleshooting

## pytest breaks on collection (ROS plugin)
On machines with a ROS install (e.g. `/opt/ros/jazzy`) on `PYTHONPATH`, pytest
auto-loads ROS plugins (`launch_testing`) that fail to import and abort
collection. Use the clean-env target:

```
make test          # runs: env -u PYTHONPATH uv run pytest
```

In CI this is unnecessary (no ROS), so `uv run pytest` is used there.

## Context length too small (Ollama)
Ollama's default context is small on cards under 24 GiB. Set context per alias
in the hardware profile; see `docs/hardware.md` (M2/M8).

## Container cannot reach localhost Ollama
The gateway runs in a hardened container (D7) using **host networking**, so it
reaches Ollama on `127.0.0.1` without exposing Ollama beyond localhost. Do not
bind Ollama to all interfaces.

## Malformed tool calls from small models
Small local models often emit malformed tool calls. Run `uwu models bench`
(includes a tool-call test) and keep each agent's tool list short (~8–10).

## VRAM exhaustion (OOM)
Symptoms: Ollama returns `error: insufficient memory` / `CUDA out of memory`,
the gateway's model calls fail or time out, and `nvidia-smi` shows VRAM at or
near the card's total with little free.

Common causes:
- Context length set above what the tier's VRAM holds (VRAM scales roughly
  linearly with context).
- More than one resident chat model loaded at once (only one should be
  resident per tier; see `docs/hardware.md`).
- A model too large for the tier (e.g. 14B on a 6 GB card).
- Embeddings accidentally on GPU (`num_gpu: 99`); embeddings must use
  `num_gpu: 0` (CPU).
- Other GPU consumers (desktop compositor, browser, another local LLM) sharing
  the card.

Fixes, in order:
1. Lower the alias `context` in `profiles/hardware/<tier>.yaml` (e.g. 8192 →
   4096 on vram-6/vram-12).
2. Switch to a smaller alias/model (e.g. `coder` 14B → `fast` 8B/4B) and
   reload the gateway (`uv run uwu gateway stop`, then `uv run uwu gateway start`).
3. Confirm `embed` alias uses `num_gpu: 0`.
4. Move to a larger tier (`vram-12`/`vram-24`) or `cpu-only` if no GPU headroom
   remains; select the tier with `uv run uwu mode --mode local`, then stop and
   start the gateway.
5. Close other GPU consumers, then retry.

Verify after a fix: `uv run uwu doctor` reports the tier and `nvidia-smi` shows free
VRAM above the model's working set before starting an agent.

## Wayland and GUI automation
Host-level input tools (PyAutoGUI, xdotool) do not work on Wayland. GUI
automation runs in a container with a virtual display (Xvfb + VNC).