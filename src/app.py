#!/usr/bin/env python3
"""Local app: python src/app.py  ->  http://127.0.0.1:8765

Runs only on your machine. Nothing is uploaded or stored elsewhere.
Public repos are cloned into a temp cache; results go to digests/ (public) or private/ (local repos).
"""
import argparse, json, mimetypes, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract, to_scene  # noqa: E402

STATIC = {"app": ROOT / "app", "estimator": ROOT / "estimator"}
RUN_DIRS = {"digests": ROOT / "digests", "private": ROOT / "private"}
API_HEADER = "X-Requested-By"  # a custom header forces a CORS preflight, so other sites cannot call the API
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server_version = "shape-of-repos"

    def log_message(self, fmt, *args):
        sys.stderr.write("  " + fmt % args + "\n")

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _api_ok(self):
        if not self._host_ok() or self.headers.get(API_HEADER) != "shape-of-repos":
            self._send(403, {"error": "Forbidden"})
            return False
        return True

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "Forbidden"})
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self._static(STATIC["app"] / "index.html")
        if url.path == "/api/runs":
            return self._api_ok() and self._send(200, list_runs())
        if url.path == "/api/run":
            if not self._api_ok():
                return
            f = (parse_qs(url.query).get("file") or [""])[0]
            d, p = load_run(f)
            if not d:
                return self._send(404, {"error": "Run not found"})
            return self._send(200, {"file": f, "digest": d, "scene": to_scene.scene(d)})
        parts = url.path.strip("/").split("/", 1)
        if parts[0] in STATIC:
            base = STATIC[parts[0]].resolve()
            target = (base / (parts[1] if len(parts) > 1 and parts[1] else "index.html")).resolve()
            if base in target.parents or target == base / "index.html":
                return self._static(target)
        self._send(404, {"error": "Not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/run" or not self._api_ok():
            return self._send(404, {"error": "Not found"}) if self._host_ok() else None
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000)) or b"{}")
            src, as_of = str(body.get("src", "")).strip(), (body.get("as_of") or None)
            with LOCK:  # one clone at a time
                d = extract.extract(src, extract.default_work(), as_of)
            out = RUN_DIRS["digests" if d["kind"] == "github" else "private"]
            out.mkdir(exist_ok=True)
            f = out / extract.file_name(d)
            f.write_text(json.dumps(d, indent=1))
            self._send(200, {"file": f"{out.name}/{f.name}", "digest": d, "scene": to_scene.scene(d)})
        except Exception as e:  # report, never crash the server
            self._send(400, {"error": str(e)[:400]})

    def _static(self, path: Path):
        if not path.is_file():
            return self._send(404, {"error": "Not found"})
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._send(200, path.read_bytes(), ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))


def list_runs():
    runs = []
    for name, folder in RUN_DIRS.items():
        for f in sorted(folder.glob("*.json")) if folder.exists() else []:
            try:
                d = json.loads(f.read_text())
                runs.append({"file": f"{name}/{f.name}", "repo": d["repo"], "sha": d["sha"], "as_of": d.get("as_of"),
                             "commit_date": d.get("commit_date"), "load": d["load"]["tokens"],
                             "risks": [r["id"] for r in d["risks"]], "private": name == "private"})
            except (ValueError, KeyError):
                continue
    return runs


def load_run(rel: str):
    folder, _, name = rel.partition("/")
    if folder not in RUN_DIRS or "/" in name or not name.endswith(".json"):
        return None, None
    p = RUN_DIRS[folder] / name
    return (json.loads(p.read_text()), p) if p.is_file() else (None, None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{a.port}/"
    print(f"Shape of repos → {url}   (Ctrl+C to stop)")
    if not a.no_open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
