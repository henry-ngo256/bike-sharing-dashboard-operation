from __future__ import annotations

import os
import socket
import sys
import threading
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import webview
from werkzeug.serving import make_server

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app import _ensure_hourly_loaded, app


def _find_free_port() -> int:
    """Bind an ephemeral socket on localhost and return the assigned port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> None:
    """Start the local Flask backend and open the dashboard in a native window."""
    if getattr(sys, "frozen", False):
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")

    _ensure_hourly_loaded()
    port = _find_free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    webview.settings["ALLOW_DOWNLOADS"] = True
    try:
        webview.create_window(
            "Bike-Sharing Operations Dashboard",
            f"http://127.0.0.1:{port}/",
            width=1280,
            height=860,
            min_size=(900, 640),
        )
        webview.start()
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
