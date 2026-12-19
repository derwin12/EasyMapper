"""The operating system's own file and folder pickers, opened by the local server for its browser page.

A browser only hands a page the file's name, never its full path, and the app needs the path. The server runs on
the same machine, so it shows the picker itself.
"""
from __future__ import annotations

from pathlib import Path

# Set by the desktop app: its window's own picker, used instead of tkinter. (kind, start folder) -> path or "".
native = None

# Set by the desktop app: its window's own save dialog. (start folder, suggested file name) -> path or "".
native_save = None

PACKAGES = [("xLights sequences", "*.xsqz *.zip *.xsq"), ("All files", "*.*")]
PROGRAMS = [("xLights", "xLights.exe xLights"), ("All files", "*.*")]
XMAP_FILTER = [("xLights import mapping", "*.xmap"), ("All files", "*.*")]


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


def pick_save(suggested_path: str) -> str:
    """Where to save the .xmap, so the user sees and picks the folder (never a silent Downloads drop).

    suggested_path: a full path (folder + default file name) to start from. Returns "" if cancelled.
    """
    suggested = Path(suggested_path)
    folder = suggested.parent if suggested.parent.is_dir() else Path.home()
    name = suggested.name
    if native_save is not None:
        return native_save(str(folder), name)
    import sys
    if sys.platform == "darwin":
        return _mac_save(folder, name)
    import tkinter
    from tkinter import filedialog
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        got = filedialog.asksaveasfilename(parent=root, initialdir=str(folder), initialfile=name,
                                           defaultextension=".xmap", filetypes=XMAP_FILTER, title="Save")
    finally:
        root.destroy()
    return got


def _mac_save(folder: Path, name: str) -> str:
    import subprocess
    quoted = str(folder).replace("\\", "\\\\").replace('"', '\\"')
    name_q = name.replace("\\", "\\\\").replace('"', '\\"')
    script = (f'tell application "System Events" to activate\n'
              f'POSIX path of (choose file name with prompt "Save" default name "{name_q}" '
              f'default location (POSIX file "{quoted}"))')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else ""
