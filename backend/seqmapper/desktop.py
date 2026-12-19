"""EasyMapper as a desktop app: the same server, shown in a window of its own instead of a browser tab.

Run as `seqmapper-app`, or as the packaged EasyMapper.exe / EasyMapper.app. Without a window library it opens the browser instead.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from . import picker
from .config import work_dir

TITLE = "EasyMapper"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _quiet_logs() -> None:
    """A windowed .exe has no console: send output to a log file instead of nowhere (which would crash)."""
    if sys.stdout is None or sys.stderr is None:
        log = open(work_dir() / "easymapper.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def _serve(port: int) -> uvicorn.Server:
    from .main import app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(200):                        # up to 10 s for the first answer
        if server.started:
            break
        time.sleep(0.05)
    return server


def run() -> None:
    _quiet_logs()
    port = int(os.environ.get("SEQMAPPER_PORT") or _free_port())
    server = _serve(port)
    url = f"http://127.0.0.1:{port}"
    from .main import startup_line
    print(startup_line(url), flush=True)
    try:
        import webview
    except ImportError:
        webview = None
    if webview is None:
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        return
    window = webview.create_window(TITLE, url, width=1500, height=950, min_size=(900, 600))

    def dialog(kind: str, start: Path | None) -> str:    # the window's own picker, in front of the app
        if kind == "folder":
            got = window.create_file_dialog(webview.FileDialog.FOLDER, directory=str(start or ""))
        elif kind == "xlights" and sys.platform == "darwin":     # xLights.app: no file type to filter on
            got = window.create_file_dialog(webview.FileDialog.OPEN, directory=str(start or "/Applications"))
        elif kind == "xlights":
            got = window.create_file_dialog(webview.FileDialog.OPEN, directory=str(start or ""),
                                            file_types=("xLights (xLights.exe)", "All files (*.*)"))
        else:
            got = window.create_file_dialog(webview.FileDialog.OPEN, directory=str(start or ""),
                                            file_types=("xLights sequences (*.xsqz;*.zip;*.xsq)", "All files (*.*)"))
        return str(got[0]) if got else ""

    def save_dialog(start: str, name: str) -> str:    # the window's own Save As dialog, in front of the app
        got = window.create_file_dialog(webview.FileDialog.SAVE, directory=start, save_filename=name)
        if isinstance(got, (list, tuple)):            # pywebview's return shape has varied by version
            got = got[0] if got else ""
        return str(got) if got else ""

    picker.native = dialog
    picker.native_save = save_dialog
    store = work_dir() / "window"               # keep the page's remembered show folder between runs
    webview.start(private_mode=False, storage_path=str(store))
    server.should_exit = True                   # the window is closed: the whole app quits, nothing left running
    os._exit(0)


if __name__ == "__main__":
    run()
