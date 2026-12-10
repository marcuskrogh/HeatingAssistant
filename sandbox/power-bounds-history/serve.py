"""Serve the mock power-chart page against one static tree (before or after).

Usage: py -3 serve.py <static_root> <port>
Local only; no Home Assistant, no network beyond 127.0.0.1.
"""
from __future__ import annotations

import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = Path(sys.argv[1]).resolve()
PORT = int(sys.argv[2])


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        raw = path.split("?", 1)[0]
        if raw in ("/", "/index.html"):
            return str(HERE / "page.html")
        if raw == "/mock.js":
            return str(HERE / "mock.js")
        for prefix in ("/static/", "/ha-industrial-panel/"):
            if raw.startswith(prefix):
                return str(STATIC / raw[len(prefix):])
        return str(HERE / "missing")

    def log_message(self, fmt: str, *args) -> None:
        pass


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
