"""Gateway integration tests."""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
import tempfile
import textwrap
import threading
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest


def _find_free_port() -> int:
    """Find a free port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def mock_server(port: int | None = None):
    """Context manager for running mock OpenAI server."""
    from http.server import ThreadingHTTPServer

    from tests.mock_server.server import MockHandler

    if port is None:
        port = _find_free_port()

    server = ThreadingHTTPServer(("127.0.0.1", port), MockHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    # Wait for server to be ready
    for _ in range(50):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=0.5):
                break
        except Exception:
            time.sleep(0.05)
    else:
        server.shutdown()
        raise RuntimeError("Mock server failed to start")

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=1)


@pytest.mark.integration
def test_gateway_config_generation():
    """Test that gateway config is generated correctly for local mode."""
    from uwu.gateway import generate_gateway_config

    config_path = generate_gateway_config("local", "vram-6")
    assert config_path.exists()

    content = config_path.read_text()
    assert "ollama" in content
    # proxy must be the base URL without /v1 (llama-swap appends the request path)
    assert 'proxy: "http://127.0.0.1:11434"' in content
    assert "qwen3:4b" in content
    # C1 aliases are realized as selectors pinned to the Ollama peer model
    assert "selectors:" in content
    assert '"fast":' in content
    assert '"ollama/qwen3:4b"' in content
    assert "gemini" not in content
    assert "groq" not in content
    assert "openrouter" not in content
    # llama-swap has no `listen` config key; the address is passed via -listen
    assert "listen:" not in content


@pytest.mark.integration
def test_gateway_config_generation_hybrid():
    """Test that gateway config is generated correctly for hybrid mode."""
    from uwu.gateway import generate_gateway_config

    config_path = generate_gateway_config("hybrid", "vram-6")
    assert config_path.exists()

    content = config_path.read_text()
    assert "ollama" in content
    assert "gemini" in content
    assert "groq" in content
    assert "generativelanguage.googleapis.com" in content
    assert "api.groq.com" in content
    # API keys should be env var references, not embedded values
    assert "${{ env.GEMINI_API_KEY }}" in content
    assert "${{ env.GROQ_API_KEY }}" in content


@pytest.mark.integration
def test_gateway_validate_config():
    """Test that config validation runs without host llama-swap."""
    from uwu.gateway import generate_gateway_config, validate_config

    config_path = generate_gateway_config("local", "vram-6")
    # validate_config should work by running llama-swap in container
    valid, output = validate_config(config_path)
    assert isinstance(valid, bool)
    assert isinstance(output, str)


@pytest.mark.integration
def test_verify_local_local_mode():
    """Test verify_local passes for local mode."""
    from uwu.config.profiles import set_active_profiles
    from uwu.doctor.core import verify_local

    # Set local mode
    set_active_profiles("local", "vram-6")

    # Should pass (exit 0)
    success, msg = verify_local()
    assert success is True
    assert "Local-mode guarantee VERIFIED" in msg
    assert "✓ mode" in msg
    assert "✓ config_no_cloud" in msg


@pytest.mark.integration
def test_verify_local_hybrid_mode_fails():
    """Test verify_local fails for hybrid mode."""
    from uwu.config.profiles import set_active_profiles
    from uwu.doctor.core import verify_local

    # Set hybrid mode
    set_active_profiles("hybrid", "vram-6")

    # Should fail
    success, msg = verify_local()
    assert success is False
    assert "Local-mode guarantee FAILED" in msg
    assert "mode" in msg
    assert "hybrid" in msg


@pytest.mark.integration
def test_mock_server_responses():
    """Test that mock OpenAI server returns expected responses."""
    with mock_server() as base_url:
        # Test /v1/models
        req = urllib.request.Request(f"{base_url}/v1/models")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "data" in data
            assert len(data["data"]) > 0

        # Test /v1/chat/completions (simple)
        payload = json.dumps(
            {
                "model": "mock-fast",
                "messages": [{"role": "user", "content": "Hello"}],
            }
        ).encode()
        req = urllib.request.Request(
            f"{base_url}/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "choices" in data
            assert len(data["choices"]) > 0

        # Test /v1/chat/completions with tool call
        payload = json.dumps(
            {
                "model": "mock-fast",
                "messages": [{"role": "user", "content": "Weather in Tokyo"}],
                "tools": [{"type": "function", "function": {"name": "get_weather"}}],
            }
        ).encode()
        req = urllib.request.Request(
            f"{base_url}/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "choices" in data
            assert "tool_calls" in data["choices"][0]["message"]

        # Test /v1/embeddings
        payload = json.dumps(
            {
                "model": "mock-embed",
                "input": "test",
            }
        ).encode()
        req = urllib.request.Request(
            f"{base_url}/v1/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "data" in data
            assert len(data["data"]) > 0


@pytest.mark.integration
def test_models_bench_context():
    """Test context-length benchmark runs against the mock server."""
    from uwu.models.bench import run_context_test

    with mock_server() as base_url:
        import os

        os.environ["UWU_GATEWAY_URL"] = f"{base_url}/v1"

        result = run_context_test("test-model", 4096)
        assert result["success"] is True
        assert result["latency_ms"] is not None
        assert result["tokens"] is not None and result["tokens"] > 0
        assert result["error"] is None


@pytest.mark.integration
def test_models_bench_tool_call():
    """Test tool-call benchmark returns a valid get_weather call with a location."""
    from uwu.models.bench import run_tool_call_bench

    with mock_server() as base_url:
        import os

        os.environ["UWU_GATEWAY_URL"] = f"{base_url}/v1"

        result = run_tool_call_bench("test-model")
        assert result["success"] is True
        assert result["latency_ms"] is not None
        assert result["tokens"] is not None and result["tokens"] > 0
        assert result["error"] is None
        call = result["tool_call"]
        assert call is not None
        assert call["name"] == "get_weather"
        assert isinstance(call["arguments"], dict)
        assert "location" in call["arguments"]


LLAMA_SWAP_IMAGE = "ghcr.io/mostlygeek/llama-swap:cpu"


def _docker_available() -> bool:
    """True when a reachable Docker daemon is present."""
    if shutil.which("docker") is None:
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
    except Exception:
        return False


def _docker_image_present(image: str) -> bool:
    try:
        return (
            subprocess.run(
                ["docker", "image", "inspect", image], capture_output=True, timeout=20
            ).returncode
            == 0
        )
    except Exception:
        return False


@pytest.mark.integration
def test_gateway_routes_alias_through_llama_swap():
    """Route a chat completion by ALIAS through a real llama-swap container.

    Starts the mock OpenAI server, fronts it with llama-swap (peer + selector
    alias, the same mechanism the generated config uses), then drives a request
    by alias and asserts a real completion with token usage.
    """
    if not _docker_available():
        pytest.skip("docker not available")
    if not _docker_image_present(LLAMA_SWAP_IMAGE):
        pytest.skip(f"{LLAMA_SWAP_IMAGE} not present")

    mock_port = _find_free_port()
    gw_port = _find_free_port()
    container = f"uwu-test-gw-{mock_port}"

    config = textwrap.dedent(
        f"""\
        healthCheckTimeout: 30
        peers:
          mock:
            proxy: "http://127.0.0.1:{mock_port}"
            models:
              - "mock-fast"
        selectors:
          fast:
            strategy: pin
            targets:
              - "mock/mock-fast"
        """
    )

    with mock_server(port=mock_port), tempfile.TemporaryDirectory() as td:
        cfg = Path(td) / "config.yaml"
        cfg.write_text(config)
        run = subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                container,
                "--network",
                "host",
                "-v",
                f"{cfg}:/config.yaml:ro",
                LLAMA_SWAP_IMAGE,
                "-config",
                "/config.yaml",
                "-listen",
                f"127.0.0.1:{gw_port}",
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert run.returncode == 0, f"docker run failed: {run.stderr}"

        base = f"http://127.0.0.1:{gw_port}"
        try:
            ready = False
            for _ in range(150):
                try:
                    with urllib.request.urlopen(f"{base}/v1/models", timeout=1) as resp:
                        if resp.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(0.2)
            assert ready, "llama-swap /v1/models did not become ready"

            payload = json.dumps(
                {"model": "fast", "messages": [{"role": "user", "content": "Hello"}]}
            ).encode()
            req = urllib.request.Request(
                f"{base}/v1/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                assert resp.status == 200
                data = json.loads(resp.read().decode())

            content = data["choices"][0]["message"].get("content")
            assert content, "empty completion content"
            assert data["usage"]["total_tokens"] > 0
        finally:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=30)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
