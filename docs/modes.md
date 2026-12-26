# Modes and privacy

- **local** — nothing leaves the machine. Sanitized env, no cloud backends, gateway on loopback. Verify with `uwu doctor --verify-local`.
- **hybrid** — local first; free cloud (Gemini, Groq) only as last step, only for projects whose `.workstation.yaml` allows it. Free tiers may train on inputs — warn users.

Switch: `uwu mode local|hybrid` (regenerates config + restarts gateway).
