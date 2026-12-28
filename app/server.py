import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PAGE = Path(__file__).with_name("index.html").read_bytes()


def health():
    return {
        "status": "ok",
        "version": os.environ.get("APP_VERSION", "v1"),
        "revision": os.environ.get("APP_REVISION", "local"),
        "namespace": os.environ.get("POD_NAMESPACE"),
        "pod": os.environ.get("POD_NAME"),
        "node": os.environ.get("NODE_NAME"),
        "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.reply(200, "text/html", PAGE)
        elif path in ("/api/health", "/healthz"):
            self.reply(200, "application/json", json.dumps(health()).encode())
        else:
            self.reply(404, "application/json", b'{"error":"not found"}')

    def reply(self, code, mime, data):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_HEAD = do_GET


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f"Listening on {host}:{server.server_port}", flush=True)
        server.serve_forever()
