"""Build the desktop app: the page, the server and the matcher in one program (no Python needed to run it).

    backend\.venv\Scripts\pip install -e "backend[app]"
    backend\.venv\Scripts\python packaging\build_app.py

On Windows the result is dist\EasyMapper.exe at the repository root (or in the folder given as the first argument).
On a Mac it is dist/EasyMapper.app, plus dist/EasyMapper-mac.zip to hand out (PyInstaller cannot build for one
system on another: the Mac build runs on a Mac, e.g. the release workflow's macOS job).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent


def main() -> None:
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "dist"
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if npm is None:
        sys.exit("npm not found: Node is needed to build the page")
    subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True)
    mac = sys.platform == "darwin"
    icon = HERE / ("easymapper.icns" if mac else "easymapper.ico")
    args = [
        sys.executable, "-m", "PyInstaller", str(HERE / "launch.py"),
        "--name", "EasyMapper", "--windowed", "--noconfirm", "--clean",
        # a Mac app is a folder (EasyMapper.app); one-file windowed apps are deprecated there
        *(["--onedir", "--osx-bundle-identifier", "io.github.derwin12.easymapper"] if mac else ["--onefile"]),
        "--distpath", str(out), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--add-data", f"{ROOT / 'frontend' / 'dist'}{';' if sys.platform == 'win32' else ':'}frontend_dist",
        "--paths", str(ROOT / "backend"),
        "--collect-submodules", "uvicorn", "--collect-submodules", "seqmapper",
        "--hidden-import", "webview",
    ]
    if icon.is_file():
        args += ["--icon", str(icon)]
    subprocess.run(args, check=True)
    if mac:
        # ditto keeps the bundle's links and permissions, which a plain zip loses
        bundle, archive = out / "EasyMapper.app", out / "EasyMapper-mac.zip"
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(bundle), str(archive)], check=True)
        print("built", bundle, "and", archive)
    else:
        print("built", out / ("EasyMapper.exe" if sys.platform == "win32" else "EasyMapper"))


if __name__ == "__main__":
    main()
