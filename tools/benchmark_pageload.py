"""Local page-load benchmark: raw QtWebEngine vs arkBrowse window.

Serves a synthetic page (60 subresources, 5 ms server delay each) from
127.0.0.1 so network variance is removed; what remains is browser-side
overhead (interceptor, stats refresh, UI wiring). Real websites add
DNS/TLS/server time on top — the owner's Windows/network run is the
final proof. Run headless:

  QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu" \
      python tools/benchmark_pageload.py
"""

from __future__ import annotations

import os
import statistics
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SUBRESOURCES = 60
REPEATS = 5


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # quiet
        pass

    def do_GET(self):
        if self.path == "/":
            tags = "".join(
                f'<script src="/r{i}.js"></script>' if i % 3 == 0
                else f'<img src="/r{i}.png">' if i % 3 == 1
                else f'<link rel="stylesheet" href="/r{i}.css">'
                for i in range(SUBRESOURCES)
            )
            body = f"<html><head><title>bench</title>{tags}</head><body>bench</body></html>"
            payload, ctype = body.encode(), "text/html"
        else:
            time.sleep(0.005)
            if self.path.endswith(".js"):
                payload, ctype = b"void 0;", "text/javascript"
            elif self.path.endswith(".css"):
                payload, ctype = b"body{color:#111}", "text/css"
            else:  # 1x1 png
                payload = bytes.fromhex(
                    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000a49444154789c6360000000020001e221bc3300000000"
                    "49454e44ae426082"
                )
                ctype = "image/png"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(payload)


def wait_load(app, view, url, timeout=30.0):
    from PyQt6.QtCore import QUrl

    done = []
    view.loadFinished.connect(lambda ok: done.append(ok))
    start = time.perf_counter()
    view.setUrl(QUrl(url))
    while not done and time.perf_counter() - start < timeout:
        app.processEvents()
        time.sleep(0.002)
    return (time.perf_counter() - start) * 1000


def main() -> int:
    t0 = time.perf_counter()
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineCore import QWebEngineProfile
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    app = QApplication.instance() or QApplication(["arkbrowse-bench"])
    app.arkbrowse_windows = getattr(app, "arkbrowse_windows", [])
    print(f"Qt import + app: {(time.perf_counter() - t0) * 1000:.0f} ms")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    # Raw QtWebEngine, ephemeral profile, no interceptor.
    raw_profile = QWebEngineProfile(app)
    raw = QWebEngineView()
    raw.setPage(__import__("PyQt6.QtWebEngineCore", fromlist=["QWebEnginePage"]).QWebEnginePage(raw_profile, raw))
    raw.resize(1280, 800)
    raw_times = [wait_load(app, raw, url + f"?r={i}") for i in range(REPEATS)]
    print(f"raw QtWebEngine load ms: {[round(t) for t in raw_times]} "
          f"median {statistics.median(raw_times):.0f}")

    # arkBrowse window (interceptor, shield refresh, UI wiring).
    t0 = time.perf_counter()
    from core.settings import SettingsManager
    from core.window import BrowserWindow

    with tempfile.TemporaryDirectory() as d:
        sm = SettingsManager(path=os.path.join(d, "s.json"))
        win = BrowserWindow(sm)
        win.resize(1320, 840)
        win.show()
        app.processEvents()
        print(f"arkBrowse window construct+show: {(time.perf_counter() - t0) * 1000:.0f} ms")
        view = win.current_view()
        ark_times = [wait_load(app, view, url + f"?a={i}") for i in range(REPEATS)]
        print(f"arkBrowse load ms: {[round(t) for t in ark_times]} "
              f"median {statistics.median(ark_times):.0f}")
        # Repeat load (memory cache warm).
        warm = [wait_load(app, view, url) for _ in range(REPEATS)]
        print(f"arkBrowse warm-cache load ms: {[round(t) for t in warm]} "
              f"median {statistics.median(warm):.0f}")
        # New tab creation.
        t0 = time.perf_counter()
        for _ in range(5):
            win.add_tab()
        app.processEvents()
        print(f"5 new tabs: {(time.perf_counter() - t0) * 1000:.0f} ms")
        win.close()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
