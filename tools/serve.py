"""Local dev server for the Aurora Tech site, with caching disabled.

    python tools/build.py            # generate the pages into dist/ (again after editing src/ or content/)
    python tools/serve.py            # http://127.0.0.1:5173
    python tools/serve.py 8080

Pages come from dist/. The static folders (css, js, assets, vendor) are served straight from
the source tree, so edits to code and styles show up on a plain reload, without a rebuild.
Unknown paths get the site's own 404 page, like on Vercel.
"""
import http.server
import os
import posixpath
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
LIVE = ("/css/", "/js/", "/assets/", "/vendor/")


class DevHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".glb": "model/gltf-binary",
        ".wasm": "application/wasm",
        ".webmanifest": "application/manifest+json",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIST, **kwargs)

    def translate_path(self, path):
        clean = posixpath.normpath(urllib.parse.unquote(path.split("?", 1)[0].split("#", 1)[0]))
        if clean.startswith(LIVE) or clean == "/favicon.ico":
            return os.path.join(ROOT, "public", *[p for p in clean.split("/") if p and p != ".."])
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        page = os.path.join(DIST, "404.html")
        if code == 404 and os.path.exists(page):
            with open(page, "rb") as f:
                body = f.read()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        super().send_error(code, message, explain)

    def log_message(self, fmt, *args):
        pass


class DevServer(http.server.ThreadingHTTPServer):
    # a page asks for all its modules at once; the default queue of 5 would refuse some of them
    request_queue_size = 256


if __name__ == "__main__":
    if not os.path.isdir(DIST):
        sys.exit("dist/ not found: run  python tools/build.py  first")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
    with DevServer(("127.0.0.1", port), DevHandler) as httpd:
        print(f"Aurora Tech -> http://127.0.0.1:{port}", flush=True)
        httpd.serve_forever()
