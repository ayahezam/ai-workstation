# Install — Ubuntu 24.04 / Pop!_OS 24.04

## Prerequisites
- Python 3.12, `uv` (pinned, see MODULES.md)
- Docker (user in `docker` group)
- Ollama (for local models) — bind to 127.0.0.1 only
- Git + SSH key for the repo

## Steps
```bash
git clone git@github.com:ayahezam/ai-workstation.git
cd ai-workstation
uv sync --extra dev --extra notebook --extra knowledge --extra browser --extra reports --extra mcp
# Playwright browser binaries (once): uv run playwright install chromium
# Docker sandbox image: docker build -t uwu-sandbox:latest sandbox/
cp .env.example .env   # fill keys for hybrid mode only
uv run uwu doctor
uv run uwu init /path/to/your/project
uv run uwu gateway start
uv run uwu doctor --verify-local
```

## Verify
```bash
make check
env -u PYTHONPATH uv run pytest -m integration
```
