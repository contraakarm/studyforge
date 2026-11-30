#!/usr/bin/env python3
"""StudyForge – offline study desk for engineering courses.

    python app.py              # native macOS window (pywebview)
    python app.py --browser    # open in the default browser instead
    python app.py --server     # API/UI server only (headless, for testing)
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from backend.api import create_app  # noqa: E402


def free_port(preferred: int = 8765) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("Boş port bulunamadı")


def start_server(port: int) -> uvicorn.Server:
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True, name="studyforge-api")
    t.start()
    url = f"http://127.0.0.1:{port}/api/health"
    for _ in range(150):
        try:
            with urllib.request.urlopen(url, timeout=0.5):
                return server
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Sunucu başlatılamadı")


def main() -> None:
    ap = argparse.ArgumentParser(description="StudyForge")
    ap.add_argument("--browser", action="store_true", help="tarayıcıda aç")
    ap.add_argument("--server", action="store_true", help="yalnızca sunucu (pencere yok)")
    ap.add_argument("--port", type=int, default=int(os.environ.get("STUDYFORGE_PORT", 8765)))
    args = ap.parse_args()

    port = free_port(args.port)
    url = f"http://127.0.0.1:{port}/static/index.html"

    if args.server:
        print(f"StudyForge sunucusu: {url}")
        uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="info")
        return

    server = start_server(port)
    if not args.browser:
        try:
            import webview  # pywebview
        except ImportError:
            print("pywebview bulunamadı, tarayıcıda açılıyor. Kurulum: pip install pywebview")
            args.browser = True
        else:
            webview.create_window("StudyForge", url, width=1360, height=880, min_size=(1000, 680),
                                  background_color="#0b0f19", text_select=True)
            webview.start(private_mode=False)
            server.should_exit = True
            return

    import webbrowser
    webbrowser.open(url)
    print(f"StudyForge çalışıyor: {url}  (kapatmak için Ctrl+C)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.should_exit = True


if __name__ == "__main__":
    main()
