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

## Wayland and GUI automation
Host-level input tools (PyAutoGUI, xdotool) do not work on Wayland. GUI
automation runs in a container with a virtual display (Xvfb + VNC).