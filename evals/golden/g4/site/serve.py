"""Serve the G4 test site on a local port (localhost only)."""

from __future__ import annotations

import http.server
import os
import socketserver
import sys

SITE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8976


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quiet by default
        return


os.chdir(SITE_DIR)
with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
    print(f"serving G4 test site at http://127.0.0.1:{PORT}/")
    httpd.serve_forever()
