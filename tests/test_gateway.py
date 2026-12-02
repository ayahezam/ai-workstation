"""Gateway integration tests."""

from __future__ import annotations

import json

import pytest


@pytest.mark.integration
def test_gateway_config_generation():
    """Test that gateway config is generated correctly for local mode."""
    from uwu.gateway import generate_gateway_config

    config_path = generate_gateway_config("local", "vram-6")
    assert config_path.exists()

    content = config_path.read_text()
    assert "ollama" in content
    assert "127.0.0.1:11434" in content
    assert "qwen3-4b-instruct-q4_k_m" in content
    assert "gemini" not in content
    assert "groq" not in content
    assert "openrouter" not in content
    assert 'listen: "127.0.0.1:4000"' in content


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


@pytest.mark.integration
def test_gateway_validate_config():
    """Test that config validation runs without host llama-swap."""
    from uwu.gateway import generate_gateway_config, validate_config

    config_path = generate_gateway_config("local", "vram-6")
    # validate_config should work by running llama-swap in container
    # This may fail if docker image not available, but shouldn't crash
    valid, output = validate_config(config_path)
    # We can't assert valid without the image, but should not crash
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
    import threading
    import time
    import urllib.request

    # Start mock server in background
    from tests.mock_server.server import run_server

    server_ready = threading.Event()

    def run():
        import tests.mock_server.server as server_module

        server_module.PORT = 4001
        server_module.HOST = "127.0.0.1"
        server_ready.set()
        run_server()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    server_ready.wait()
    time.sleep(0.5)  # Give server time to start

    try:
        # Test /v1/models
        req = urllib.request.Request("http://127.0.0.1:4001/v1/models")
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
            "http://127.0.0.1:4001/v1/chat/completions",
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
            "http://127.0.0.1:4001/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "choices" in data
            # Should have tool call
            assert "tool_calls" in data["choices"][0]["message"]

        # Test /v1/embeddings
        payload = json.dumps(
            {
                "model": "mock-embed",
                "input": "test",
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:4001/v1/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert "data" in data
            assert len(data["data"]) > 0

    finally:
        pass  # Server runs in daemon thread


@pytest.mark.integration
def test_models_bench_context():
    """Test context-length benchmark runs."""
    # This requires a running gateway - skip if not available
    # For now just test the function doesn't crash with mock
    import os

    from uwu.models.bench import run_context_test

    os.environ["UWU_GATEWAY_URL"] = "http://127.0.0.1:4001/v1"

    # Start mock server
    import threading
    import time

    from tests.mock_server.server import run_server

    server_ready = threading.Event()

    def run():
        import tests.mock_server.server as server_module

        server_module.PORT = 4001
        server_module.HOST = "127.0.0.1"
        server_ready.set()
        run_server()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    server_ready.wait()
    time.sleep(0.5)

    try:
        result = run_context_test("test-model", 4096)
        assert "success" in result
        assert "latency_ms" in result
    finally:
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
