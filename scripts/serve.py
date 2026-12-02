"""Local development only: binds loopback, serves UI and same-origin API."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.service import handle


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            return self.respond(200, (ROOT / "web/index.html").read_bytes(), "text/html; charset=utf-8")
        if path in ("/app.js", "/style.css"):
            return self.respond(200, (ROOT / "web" / path[1:]).read_bytes(), "text/javascript; charset=utf-8" if path.endswith(".js") else "text/css; charset=utf-8")
        status, result = handle("GET", path.removeprefix("/api"))
        self.respond(status, json.dumps(result, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = -1
        if not 0 <= size <= 10000:
            return self.respond(413, b'{"error":"Request too large"}', "application/json")
        status, result = handle("POST", urlsplit(self.path).path.removeprefix("/api"), self.rfile.read(size))
        self.respond(status, json.dumps(result, ensure_ascii=False).encode(), "application/json; charset=utf-8")


if __name__ == "__main__":
    print("Local preview: http://127.0.0.1:8765", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
