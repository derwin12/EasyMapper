"""Where things live: the xLights executable and seqmapper's working folder."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

LAYOUT_FILE = "xlights_rgbeffects.xml"
NETWORKS_FILE = "xlights_networks.xml"


def settings() -> dict:
    """The app's own settings (where xLights is), kept in the working folder."""
    import json
    try:
        return json.loads((work_dir() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_setting(key: str, value) -> None:
    import json
    data = {**settings(), key: value}
    (work_dir() / "settings.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def xlights_binary(path: str | Path) -> Path:
    """The program inside a picked path: a Mac's xLights.app is a folder that holds Contents/MacOS/xLights."""
    p = Path(path)
    if p.suffix.lower() == ".app" and p.is_dir():
        return p / "Contents" / "MacOS" / "xLights"
    return p


def is_xlights(path: str | Path) -> bool:
    p = xlights_binary(path)
    return p.is_file() and p.stem.lower() == "xlights"


def _registry_xlights() -> list[Path]:
    """Where the Windows installer put xLights, from its uninstall entry (any install folder)."""
    try:
        import winreg
    except ImportError:
        return []
    out = []
    key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                root = winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    sub = winreg.OpenKey(root, winreg.EnumKey(root, i))
                    if "xlights" not in str(winreg.QueryValueEx(sub, "DisplayName")[0]).lower():
                        continue
                    for name in ("InstallLocation", "DisplayIcon"):
                        try:
                            v = str(winreg.QueryValueEx(sub, name)[0]).split(",")[0].strip('"')
                        except OSError:
                            continue
                        out.append(Path(v) / "xLights.exe" if not v.lower().endswith(".exe") else Path(v))
                except OSError:
                    continue
    return out


def find_xlights() -> Path | None:
    """The installed xLights binary, or None: SEQMAPPER_XLIGHTS, then the one picked in the app, then the usual
    places and the Windows installer's record."""
    env = os.environ.get("SEQMAPPER_XLIGHTS")
    if env:
        return Path(env) if Path(env).is_file() else None
    picked = settings().get("xlights")
    if picked and is_xlights(picked):
        return xlights_binary(picked)
    candidates: list[Path] = []
    if sys.platform == "win32":
        for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if root:
                candidates.append(Path(root) / "xLights" / "xLights.exe")
        candidates += _registry_xlights()
    elif sys.platform == "darwin":
        for apps in (Path("/Applications"), Path.home() / "Applications"):
            candidates.append(apps / "xLights.app" / "Contents" / "MacOS" / "xLights")
    else:
        found = shutil.which("xLights")
        if found:
            candidates.append(Path(found))
        candidates.append(Path("/usr/bin/xLights"))
    return next((c for c in candidates if c.is_file()), None)


def work_dir() -> Path:
    """Per-user scratch area for extracted packages and renders. SEQMAPPER_WORK overrides it."""
    env = os.environ.get("SEQMAPPER_WORK")
    if env:
        base = Path(env)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "seqmapper"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "seqmapper"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "seqmapper"
    base.mkdir(parents=True, exist_ok=True)
    return base


def dev_defaults() -> dict:
    """Prefilled paths for testing: backend/dev_defaults.json (git-ignored) or SEQMAPPER_DEFAULTS."""
    import json

    path = Path(os.environ.get("SEQMAPPER_DEFAULTS") or Path(__file__).resolve().parents[1] / "dev_defaults.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
