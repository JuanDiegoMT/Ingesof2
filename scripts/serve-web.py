"""LAN preview with a same-origin proxy to the local AgroDecide API.
Run: .venv\\Scripts\\python.exe scripts/serve-web.py
"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def proxy(self):
        path = urlsplit(self.path).path
        if not (path.startswith("/api/v1/") or path == "/openapi.yaml"):
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 16384:
                self.send_error(413)
                return
            body = self.rfile.read(size) if size else None
            headers = {key: self.headers[key] for key in ("Content-Type", "Authorization") if key in self.headers}
            request = Request("http://127.0.0.1:8000" + self.path, data=body, headers=headers, method=self.command)
            try:
                response = urlopen(request, timeout=15)
            except HTTPError as error:
                response = error
            with response:
                data = response.read()
                self.send_response(response.status)
                self.send_header("Content-Type", response.headers.get("Content-Type", "application/json"))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
        except ValueError:
            self.send_error(400)
        except (URLError, TimeoutError):
            self.send_error(502, "AgroDecide API is unavailable on port 8000")

    def do_GET(self):
        if urlsplit(self.path).path.startswith("/api/") or self.path == "/openapi.yaml":
            self.proxy()
        else:
            super().do_GET()

    do_POST = do_PUT = do_DELETE = proxy

if __name__ == "__main__":
    print("AgroDecide web preview on port 8082 (this PC only)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8082), Handler).serve_forever()

