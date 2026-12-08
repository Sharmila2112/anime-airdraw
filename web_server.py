"""
web_server.py — Lightweight HTTP server for the web control panel.
Serves static files, REST API, and MJPEG video stream.
No external dependencies — uses only Python stdlib.
"""

import http.server
import json
import os
import threading
import time
from urllib.parse import urlparse


# ─── Resolve anime engine HTML path ───────────────────────────────────────────
def _find_anime_html():
    """Find the anime effect engine HTML from multiple possible locations."""
    base = os.path.dirname(__file__)
    candidates = [
        os.path.join(base, "static", "anime.html"),
        os.path.join(base, "anime_effect_engine.html"),
        os.path.join(os.path.expanduser("~"), "Downloads", "anime-effect-engine.html"),
    ]
    for p in candidates:
        if os.path.isfile(p) and os.path.getsize(p) > 100:
            return p
    return None


# Settings the control panel may change, with a validator for each.
# Anything else in a POST body is ignored, so a request can never overwrite
# internal state such as `running` or the frame buffer.
def _int_in(lo, hi):
    return lambda v: int(v) if lo <= int(v) <= hi else None


def _float_in(lo, hi):
    return lambda v: float(v) if lo <= float(v) <= hi else None


ALLOWED_SETTINGS = {
    "color_idx": _int_in(0, 7),
    "power_mode": _int_in(0, 4),
    "bloom_strength": _float_in(0.0, 1.0),
    "cam_darken": _float_in(0.1, 0.8),
    "trail_count": _int_in(1, 8),
    "show_fps": lambda v: v if isinstance(v, bool) else None,
}


def apply_settings(state, body):
    """Validate and apply a settings dict. Returns the keys that were applied."""
    applied = []
    if not isinstance(body, dict):
        return applied
    for key, raw in body.items():
        validator = ALLOWED_SETTINGS.get(key)
        if validator is None:
            continue
        try:
            value = validator(raw)
        except (TypeError, ValueError):
            continue
        if value is not None:
            setattr(state, key, value)
            applied.append(key)
    return applied


def resolve_static_path(static_dir, url_path):
    """Map a URL path to a file inside static_dir, or None if it escapes it."""
    root = os.path.realpath(static_dir)
    candidate = os.path.realpath(os.path.join(root, url_path.lstrip("/\\")))
    if os.path.commonpath([root, candidate]) != root:
        return None
    return candidate


def is_same_origin(origin, port):
    """True when a request comes from this server's own page (or not from a browser page)."""
    if not origin:
        return True  # curl, scripts and same-origin navigations may omit Origin
    return origin in (f"http://localhost:{port}", f"http://127.0.0.1:{port}")


class WebServer:
    """HTTP server with REST API, static files, and MJPEG streaming."""

    def __init__(self, state, port=8420):
        self.state = state
        self.port = port
        self._static_dir = os.path.join(os.path.dirname(__file__), "static")
        self._server = None

    def start(self):
        """Start server in a daemon thread."""
        handler = self._make_handler()
        self._server = http.server.HTTPServer(("127.0.0.1", self.port), handler)
        self._server.timeout = 0.5
        t = threading.Thread(target=self._run, daemon=True)
        t.start()
        print(f"[UI] Web Dashboard     → http://localhost:{self.port}")
        print(f"[UI] MJPEG Stream      → http://localhost:{self.port}/api/stream")
        print(f"[UI] Anime Effect Engine → http://localhost:{self.port}/anime")

    def _run(self):
        while self.state.running:
            self._server.handle_request()

    def _make_handler(self):
        state = self.state
        static_dir = self._static_dir
        port = self.port
        anime_html_path = _find_anime_html()

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass  # silence logs

            def _cors(self):
                # The control panel is served from this same origin, so no
                # cross-origin access is granted. (A wildcard here would let any
                # website the user visits read and drive the local API.)
                pass

            def _json_response(self, data, code=200):
                body = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self._cors()
                self.end_headers()
                self.wfile.write(body)

            def _serve_file(self, file_path):
                ext = os.path.splitext(file_path)[1]
                ctypes = {
                    ".html": "text/html; charset=utf-8",
                    ".css": "text/css; charset=utf-8",
                    ".js": "application/javascript; charset=utf-8",
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".svg": "image/svg+xml",
                    ".ico": "image/x-icon",
                    ".woff2": "font/woff2",
                    ".woff": "font/woff",
                }
                self.send_response(200)
                self.send_header("Content-Type", ctypes.get(ext, "text/plain"))
                self._cors()
                self.end_headers()
                with open(file_path, "rb") as f:
                    self.wfile.write(f.read())

            def do_OPTIONS(self):
                self.send_response(204)
                self._cors()
                self.end_headers()

            def do_GET(self):
                path = urlparse(self.path).path

                # ── MJPEG Stream ──
                if path == "/api/stream":
                    self.send_response(200)
                    self.send_header("Content-Type",
                                     "multipart/x-mixed-replace; boundary=frame")
                    self.send_header("Cache-Control", "no-cache, no-store")
                    self.send_header("Pragma", "no-cache")
                    self._cors()
                    self.end_headers()
                    try:
                        while state.running:
                            frame_data = state.get_frame()
                            if frame_data is not None:
                                self.wfile.write(b"--frame\r\n")
                                self.wfile.write(b"Content-Type: image/jpeg\r\n")
                                self.wfile.write(f"Content-Length: {len(frame_data)}\r\n".encode())
                                self.wfile.write(b"\r\n")
                                self.wfile.write(frame_data)
                                self.wfile.write(b"\r\n")
                                self.wfile.flush()
                            time.sleep(0.025)  # ~40fps cap for streaming
                    except (BrokenPipeError, ConnectionResetError,
                            ConnectionAbortedError, OSError):
                        pass
                    return

                # ── Single frame snapshot ──
                if path == "/api/snapshot":
                    frame_data = state.get_frame()
                    if frame_data:
                        self.send_response(200)
                        self.send_header("Content-Type", "image/jpeg")
                        self.send_header("Content-Length", str(len(frame_data)))
                        self.send_header("Cache-Control", "no-cache")
                        self._cors()
                        self.end_headers()
                        self.wfile.write(frame_data)
                    else:
                        self._json_response({"error": "no frame"}, 503)
                    return

                # ── API Status ──
                if path == "/api/status":
                    self._json_response({
                        "fps": round(state.fps, 1),
                        "gesture": state.gesture,
                        "color_idx": state.color_idx,
                        "power_mode": state.power_mode,
                        "bloom_strength": state.bloom_strength,
                        "cam_darken": state.cam_darken,
                        "trail_count": state.trail_count,
                        "show_fps": state.show_fps,
                    })
                    return

                # ── Anime Effect Engine (separate system) ──
                if path == "/anime":
                    if anime_html_path and os.path.isfile(anime_html_path):
                        self._serve_file(anime_html_path)
                    else:
                        self.send_response(404)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(b"<h1>Anime Effect Engine HTML not found</h1>"
                                         b"<p>Place anime-effect-engine.html in Downloads or static/anime.html</p>")
                    return

                # ── Static files ──
                if path == "/" or path == "":
                    path = "/index.html"
                file_path = resolve_static_path(static_dir, path)
                if file_path and os.path.isfile(file_path):
                    self._serve_file(file_path)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                path = urlparse(self.path).path

                # Block cross-site requests: browsers send "simple" POSTs to
                # localhost even when the page cannot read the response.
                if not is_same_origin(self.headers.get("Origin"), port):
                    self._json_response({"error": "forbidden"}, 403)
                    return

                if path == "/api/clear":
                    state.request_clear()
                    self._json_response({"ok": True})

                elif path == "/api/quit":
                    state.running = False
                    self._json_response({"ok": True})

                elif path == "/api/settings":
                    try:
                        length = int(self.headers.get("Content-Length", 0))
                        body = json.loads(self.rfile.read(length)) if length else {}
                    except (ValueError, UnicodeDecodeError):
                        self._json_response({"error": "invalid JSON"}, 400)
                        return
                    applied = apply_settings(state, body)
                    self._json_response({"ok": True, "applied": applied})

                else:
                    self._json_response({"error": "not found"}, 404)

        return Handler
