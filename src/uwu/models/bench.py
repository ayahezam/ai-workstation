"""Model benchmarking: context-length test and tool-call bench."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class BenchResult:
    alias: str
    test: str
    success: bool
    latency_ms: float | None = None
    tokens: int | None = None
    error: str | None = None
    tool_call: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "alias": self.alias,
            "test": self.test,
            "success": self.success,
            "latency_ms": self.latency_ms,
            "tokens": self.tokens,
            "error": self.error,
            "tool_call": self.tool_call,
        }


DEFAULT_GATEWAY_URL = "http://127.0.0.1:4000/v1"


def _gateway_url() -> str:
    """Resolve the gateway base URL on every call.

    Read ``UWU_GATEWAY_URL`` at call time (not import time) so tests and callers
    can point the bench at a different endpoint after import.
    """
    return os.environ.get("UWU_GATEWAY_URL", DEFAULT_GATEWAY_URL)


def _chat_completion(
    model: str,
    messages: list[dict[str, str]],
    tools: list[dict] | None = None,
    stream: bool = False,
    timeout: int = 120,
) -> tuple[bool, dict[str, Any] | None, str | None]:
    """Make a chat completion request to the gateway."""
    import urllib.request

    payload = {
        "model": model,
        "messages": messages,
        "stream": stream,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{_gateway_url()}/chat/completions",
        data=data,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, json.loads(resp.read().decode()), None
    except Exception as e:
        return False, None, str(e)


def run_context_test(alias: str, context_limit: int) -> dict[str, Any]:
    """Run context-length test: send a prompt near the context limit.

    Args:
        alias: Model alias to test
        context_limit: Configured context length for this alias

    Returns:
        BenchResult dict
    """
    # Create a prompt that's ~80% of context limit (leaving room for response)
    # Rough estimate: 1 token ~= 4 chars for English
    target_chars = int(context_limit * 0.8 * 4)

    # Build a repetitive prompt to hit the target
    base_text = "This is a test sentence to measure context length. " * 10
    repeat_count = max(1, target_chars // len(base_text))
    prompt = base_text * repeat_count
    prompt = prompt[:target_chars]

    messages = [
        {
            "role": "system",
            "content": "You are a helpful assistant. Repeat the last sentence of the user's message.",
        },
        {"role": "user", "content": prompt + "\n\nWhat was the last sentence?"},
    ]

    start = time.time()
    success, response, error = _chat_completion(alias, messages, timeout=300)
    latency = (time.time() - start) * 1000

    if not success:
        return BenchResult(
            alias=alias,
            test="context_length",
            success=False,
            latency_ms=latency,
            error=error,
        ).to_dict()

    # Check if response contains expected content
    content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
    usage = response.get("usage", {})
    total_tokens = usage.get("total_tokens", 0)

    # Success if we got a response with reasonable token usage
    test_success = total_tokens > 0 and len(content) > 0

    return BenchResult(
        alias=alias,
        test="context_length",
        success=test_success,
        latency_ms=latency,
        tokens=total_tokens,
        error=None if test_success else "Empty or invalid response",
    ).to_dict()


def run_tool_call_bench(alias: str) -> dict[str, Any]:
    """Run tool-call benchmark: ask model to call a simple function.

    Args:
        alias: Model alias to test

    Returns:
        BenchResult dict
    """
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather for a location",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string", "description": "City name"},
                        "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
                    },
                    "required": ["location"],
                },
            },
        }
    ]

    messages = [
        {"role": "user", "content": "What's the weather in Tokyo? Use the get_weather tool."},
    ]

    start = time.time()
    success, response, error = _chat_completion(alias, messages, tools=tools, timeout=300)
    latency = (time.time() - start) * 1000

    if not success:
        return BenchResult(
            alias=alias,
            test="tool_call",
            success=False,
            latency_ms=latency,
            error=error,
        ).to_dict()

    message = response.get("choices", [{}])[0].get("message", {})
    tool_calls = message.get("tool_calls", [])
    usage = response.get("usage", {})
    total_tokens = usage.get("total_tokens", 0)

    # Check if model made a valid tool call
    test_success = len(tool_calls) > 0
    parsed_call: dict[str, Any] | None = None
    if test_success:
        tc = tool_calls[0]
        if tc.get("type") != "function":
            test_success = False
        else:
            func = tc.get("function", {})
            raw_args = func.get("arguments", "{}")
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = None
                test_success = False
            if args is not None and "location" not in args:
                test_success = False
            if func.get("name") != "get_weather":
                test_success = False
            parsed_call = {
                "name": func.get("name"),
                "arguments": args if args is not None else raw_args,
            }

    return BenchResult(
        alias=alias,
        test="tool_call",
        success=test_success,
        latency_ms=latency,
        tokens=total_tokens,
        error=None if test_success else "No valid tool call in response",
        tool_call=parsed_call,
    ).to_dict()


def run_all_benchmarks(aliases: list[str] | None = None) -> dict[str, Any]:
    """Run all benchmarks for given aliases."""
    from uwu.config.profiles import get_active_profiles, load_hardware_profile

    if aliases is None:
        _mode, hardware = get_active_profiles()
        hw_profile = load_hardware_profile(hardware)
        aliases = list(hw_profile.get("aliases", {}).keys())

    results = {}
    for alias in aliases:
        hw_profile = load_hardware_profile(get_active_profiles()[1])
        alias_config = hw_profile.get("aliases", {}).get(alias)
        if not alias_config:
            continue

        print(f"Benchmarking {alias}...")
        ctx_result = run_context_test(alias, alias_config["context"])
        results[f"{alias}_context"] = ctx_result

        tool_result = run_tool_call_bench(alias)
        results[f"{alias}_tool_call"] = tool_result

    return results
