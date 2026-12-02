#!/usr/bin/env python3
"""Mock OpenAI-compatible model server for CI testing.

Provides scripted responses for:
- /v1/chat/completions (with tool call support)
- /v1/embeddings
- /v1/models

Run with: python -m tests.mock_server.server
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import urlparse

PORT = int(os.environ.get("MOCK_SERVER_PORT", "4001"))
HOST = os.environ.get("MOCK_SERVER_HOST", "127.0.0.1")


# Scripted responses for different test scenarios
SCRIPTED_RESPONSES = {
    "context_test": {
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "The last sentence was: This is a test sentence to measure context length.",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 20, "total_tokens": 1020},
    },
    "tool_call_test": {
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_123",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"location": "Tokyo", "unit": "celsius"}',
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
        "usage": {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80},
    },
    "simple_chat": {
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "Hello! I'm a mock model server for testing.",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 15, "total_tokens": 25},
    },
    "embeddings": {
        "object": "list",
        "data": [{"object": "embedding", "index": 0, "embedding": [0.1] * 1024}],
        "model": "mock-embed",
        "usage": {"prompt_tokens": 5, "total_tokens": 5},
    },
    "models_list": {
        "object": "list",
        "data": [
            {"id": "mock-fast", "object": "model", "owned_by": "mock"},
            {"id": "mock-coder", "object": "model", "owned_by": "mock"},
            {"id": "mock-embed", "object": "model", "owned_by": "mock"},
        ],
    },
}


class MockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/v1/models":
            self._send_json(SCRIPTED_RESPONSES["models_list"])
        elif path == "/health":
            self._send_text("OK")
        else:
            self._send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"

        try:
            request_data = json.loads(body)
        except json.JSONDecodeError:
            self._send_error(400, "Invalid JSON")
            return

        if path == "/v1/chat/completions":
            self._handle_chat_completions(request_data)
        elif path == "/v1/embeddings":
            self._handle_embeddings(request_data)
        else:
            self._send_error(404, "Not found")

    def _handle_chat_completions(self, data: dict[str, Any]):
        model = data.get("model", "")
        messages = data.get("messages", [])
        tools = data.get("tools")
        data.get("stream", False)

        # Determine which scripted response to use
        if tools and any("get_weather" in str(t) for t in tools):
            response = SCRIPTED_RESPONSES["tool_call_test"]
        elif len(messages) > 1 and "context length" in str(messages).lower():
            response = SCRIPTED_RESPONSES["context_test"]
        else:
            response = SCRIPTED_RESPONSES["simple_chat"]

        response["model"] = model
        self._send_json(response)

    def _handle_embeddings(self, data: dict[str, Any]):
        response = SCRIPTED_RESPONSES["embeddings"]
        response["model"] = data.get("model", "mock-embed")
        self._send_json(response)

    def _send_json(self, data: dict[str, Any], status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _send_text(self, text: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(text.encode())

    def _send_error(self, status: int, message: str):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"error": message}).encode())

    def log_message(self, format, *args):
        # Suppress default log messages
        pass


def run_server():
    server = HTTPServer((HOST, PORT), MockHandler)
    print(f"Mock OpenAI server running on http://{HOST}:{PORT}", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
