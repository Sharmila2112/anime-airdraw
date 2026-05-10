"""
Standalone server for the Anime Effect Engine.
Run: python serve_anime.py
Opens http://localhost:8421 automatically.
"""
import http.server, os, webbrowser, threading

PORT = 8421
HTML = None

# Find the anime HTML
for p in [
    os.path.join(os.path.dirname(__file__), "static", "anime.html"),
    os.path.join(os.path.dirname(__file__), "anime_effect_engine.html"),
    os.path.join(os.path.expanduser("~"), "Downloads", "anime-effect-engine.html"),
]:
    if os.path.isfile(p) and os.path.getsize(p) > 100:
        HTML = p
        break

if not HTML:
    print("ERROR: anime-effect-engine.html not found!")
    exit(1)

print(f"Serving: {HTML}")

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        with open(HTML, "rb") as f:
            self.wfile.write(f.read())
    def log_message(self, *a): pass

s = http.server.HTTPServer(("127.0.0.1", PORT), H)
print(f"Anime Effect Engine → http://localhost:{PORT}")
webbrowser.open(f"http://localhost:{PORT}")
s.serve_forever()
