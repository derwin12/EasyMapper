"""The operating system's own file and folder pickers, opened by the local server for its browser page.

A browser only hands a page the file's name, never its full path, and the app needs the path. The server runs on
the same machine, so it shows the picker itself.
"""
from __future__ import annotations

from pathlib import Path

# Set by the desktop app: its window's own picker, used instead of tkinter. (kind, start folder) -> path or "".
native = None

PACKAGES = [("xLights sequences", "*.xsqz *.zip *.xsq"), ("All files", "*.*")]
PROGRAMS = [("xLights", "xLights.exe xLights"), ("All files", "*.*")]


def pick(kind: str, start: str = "") -> str:
    """A chosen path, or "" when the picker is cancelled. kind: "sequence", "folder" or "xlights"."""
    here = Path(start.strip().strip('"')) if start.strip() else None
    while here is not None and not here.is_dir():
        here = here.parent if here.parent != here else None
    if native is not None:
        return native(kind, here)
    import sys
    if sys.platform == "darwin":
        return _mac_pick(kind, here)
    import tkinter
    from tkinter import filedialog
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)          # in front of the browser, not behind it
    try:
        if kind == "folder":
            got = filedialog.askdirectory(parent=root, initialdir=here or None, title="Your xLights show folder")
        elif kind == "xlights":
            got = filedialog.askopenfilename(parent=root, initialdir=here or None, filetypes=PROGRAMS,
                                             title="Find xLights (xLights.exe)")
        else:
            got = filedialog.askopenfilename(parent=root, initialdir=here or None, filetypes=PACKAGES,
                                             title="Vendor sequence")
    finally:
        root.destroy()
    return str(Path(got)) if got else ""


def _mac_pick(kind: str, here) -> str:
    """Tk can't open a window off the main thread on macOS (the server's request thread hangs), so ask Finder."""
    import subprocess
    prompt = {"folder": "Your xLights show folder", "xlights": "Find xLights"}.get(kind, "Vendor sequence")
    verb = "choose folder" if kind == "folder" else "choose file"
    quoted = str(here).replace("\\", "\\\\").replace('"', '\\"') if here else ""     # a folder name may hold a quote
    loc = f' default location (POSIX file "{quoted}")' if here else ""
    script = f'tell application "System Events" to activate\nPOSIX path of ({verb} with prompt "{prompt}"{loc})'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return r.stdout.strip().rstrip("/") if r.returncode == 0 and r.stdout.strip() else ""
