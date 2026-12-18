"""Local dashboard. Serve only bundled assets and indexed Motion2Meaning videos."""

import gzip
import json
import re
import subprocess
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from . import lab, paired_view, transfer_view
from .catalog import KINEMATIC_PROFILES, ROOT
from .dashboard import STATIC, Library, verified_image
from .evidence import panel
from .trace import detect

ASSETS = {
    "index.html": "text/html; charset=utf-8",
    "evidence.js": "text/javascript; charset=utf-8",
    "matched.js": "text/javascript; charset=utf-8",
    "lab.js": "text/javascript; charset=utf-8",
    "newwords.js": "text/javascript; charset=utf-8",
    "transfer.js": "text/javascript; charset=utf-8",
    "overview.js": "text/javascript; charset=utf-8",
    "matrix.js": "text/javascript; charset=utf-8",
    "practice.js": "text/javascript; charset=utf-8",
    "scenes.js": "text/javascript; charset=utf-8",
    "source.js": "text/javascript; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "compare.js": "text/javascript; charset=utf-8",
    "inspect.js": "text/javascript; charset=utf-8",
    "sync.js": "text/javascript; charset=utf-8",
    "player.js": "text/javascript; charset=utf-8",
    "ui.css": "text/css; charset=utf-8",
    "mark.svg": "image/svg+xml",
    "icons.svg": "image/svg+xml",
}


def byte_range(header, size):
    """Return the inclusive byte positions for a single range, including suffixes."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match or not any(match.groups()):
        raise ValueError("Invalid range")
    a, b = match.groups()
    start = int(a) if a else max(0, size - int(b))
    end = min(int(b), size - 1) if a and b else size - 1
    if start > end:
        raise ValueError("Unsatisfiable range")
    return start, end


@lru_cache(maxsize=2)
def cached_points(kinematic=False):
    filename = "transfer-trajectories.json.gz" if kinematic else "trajectories.json.gz"
    file = ROOT / "reports" / filename
    if file.is_file():
        with gzip.open(file, mode="rt") as stream:
            return json.load(stream)
    return {}


@lru_cache(maxsize=64)
def trajectory(video, sha256, profile="standard"):
    """Tenth-pixel coordinates, indexed by actual video frame. No reference text."""
    from .kinematics import detect as detect_kinematic

    tracker = detect_kinematic if profile in KINEMATIC_PROFILES else detect
    return {
        "sha256": sha256,
        "points": cached_points(profile in KINEMATIC_PROFILES).get(sha256)
        or [[round(v * 10) for v in p] if p else None for p in tracker(video)],
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            ),
        )
        super().end_headers()

    def reply(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def respond_json(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        self.reply(status, "application/json; charset=utf-8", raw)

    def video(self, file):
        size = file.stat().st_size
        header = self.headers.get("Range")
        try:
            start, end = byte_range(header, size) if header is not None else (0, size - 1)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(206 if header else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "private, no-store")
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        length = end - start + 1
        self.send_header("Content-Length", str(length))
        self.end_headers()
        if self.command == "HEAD":
            return
        with file.open("rb") as stream:
            stream.seek(start)
            while length > 0 and (chunk := stream.read(min(length, 128 * 1024))):
                self.wfile.write(chunk)
                length -= len(chunk)

    def dispatch(self):
        library = self.server.library
        host = self.headers.get("Host", "").partition(":")[0].lower()
        if host not in {"127.0.0.1", "localhost"}:
            return self.respond_json({"error": "Local connections only"}, 403)
        target = urlsplit(self.path)
        route = unquote(target.path)
        name = route.removeprefix("/") or "index.html"
        if name in ASSETS:
            return self.reply(200, ASSETS[name], (STATIC / name).read_bytes())
        if route == "/api/data":
            data = library.refresh(force=target.query == "refresh")
            return self.respond_json(
                dict(
                    data,
                    transfer=transfer_view.available(library),
                    newwords=lab.has_words(library),
                    matched=paired_view.available(library),
                )
            )
        if route == "/api/matched":
            return self.respond_json(paired_view.load(library))
        if route.startswith("/api/samples/"):
            return self.reply(
                200, "image/png", paired_view.preview(library, route.removeprefix("/api/samples/"))
            )
        if route == "/api/newwords":
            return self.respond_json(lab.words(library)[0])
        if route == "/api/transfer":
            return self.respond_json(transfer_view.load(library)[0])
        if route.startswith("/api/probes/"):
            return self.respond_json(panel(library, route.removeprefix("/api/probes/")))
        if route.startswith("/api/runs/"):
            return self.respond_json(library.run_detail(route.removeprefix("/api/runs/")))
        if route.startswith("/api/tasks/"):
            key = route.removeprefix("/api/tasks/")
            return self.respond_json(library.tasks[key].detail(key))
        if route.startswith("/api/input/"):
            content = verified_image(route.removeprefix("/api/input/"))
            if content is not None:
                return self.reply(200, "image/png", content)
            raise KeyError(name)
        if route.startswith(("/media/", "/api/trace/")):
            key = route.removeprefix("/media/").removeprefix("/api/trace/")
            if key.startswith(("transfer-", "newwords-")):
                lookup = lab.word_media if key.startswith("newwords-") else transfer_view.media
                file, sha, pen = lookup(library, key)
                if route.startswith("/media/"):
                    return self.video(file)
                if pen:
                    return self.respond_json(trajectory(file, sha, "kinematic-matched-v1"))
                raise KeyError(key)
            suite = library.tasks[key]
            file = suite.video(key)
            if file.is_symlink() or not file.resolve().is_relative_to(suite.folder.resolve()):
                raise KeyError(key)
            if route.startswith("/media/"):
                return self.video(file)
            if suite.has_trace(key):
                return self.respond_json(
                    trajectory(file, suite.cases[key]["sha256"], suite.info["profile"])
                )
        raise KeyError(name)

    def do_GET(self):
        try:
            self.dispatch()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass  # Scrubbing or leaving the page cancels the previous range request.
        except KeyError:
            self.respond_json({"error": "Not found"}, 404)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
            self.respond_json({"error": "Local data unavailable"}, 503)

    do_HEAD = do_GET


def make_server(library, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.library = library
    return server


def serve(roots, jobs, port, snapshots, collection=None):
    library = Library(roots, jobs, snapshots, collection)
    library.refresh()
    with make_server(library, port) as server:
        print(f"Motion2Meaning · http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
