"""Stage a show folder and render it with the installed xLights (--headless)."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .config import LAYOUT_FILE, NETWORKS_FILE
from .package import Package

VENDOR_LAYOUT_COPY = "vendor_" + LAYOUT_FILE


@dataclass
class Stage:
    show_dir: Path        # passed to xLights as -s
    xsq_dir: Path         # where the mapped .xsq is written
    media_dir: Path | None


def stage_show(user_show: Path, pkg: Package, stage_root: Path) -> Stage:
    """Build the folder xLights renders from: the user's layout + the vendor's media.

    For an extracted package the package root itself becomes the show folder (its media
    then resolves exactly as in the vendor's show); the vendor layout is kept beside it.
    A bare .xsq is staged in an empty folder and its own folder is passed as media dir.
    """
    if pkg.extracted:
        show = pkg.root
        if pkg.vendor_layout and not (show / VENDOR_LAYOUT_COPY).exists():
            pkg.vendor_layout.rename(show / VENDOR_LAYOUT_COPY)
        xsq_dir, media = pkg.xsq.parent, None
    else:
        show = stage_root / "show"
        show.mkdir(parents=True, exist_ok=True)
        xsq_dir, media = show, pkg.xsq.parent
    for name in (LAYOUT_FILE, NETWORKS_FILE):
        src = user_show / name
        if src.is_file():
            shutil.copy2(src, show / name)
    return Stage(show, xsq_dir, media)


@dataclass
class RenderResult:
    ok: bool
    returncode: int
    fseq: Path | None
    seconds: float
    log: str


def run_headless(xlights: Path, stage: Stage, xsq: Path, out_dir: Path, timeout: int = 3600) -> RenderResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(xlights), "--headless", "-s", str(stage.show_dir), "--outputdir", str(out_dir)]
    if stage.media_dir:
        cmd += ["-m", str(stage.media_dir)]
    cmd.append(str(xsq))
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    start = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout, creationflags=flags)
        code, log = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired as e:
        code, log = -1, f"Timed out after {timeout}s\n{e.stdout or ''}"
    if code != 0 and not log.strip():
        log = f"xLights exited with code {code} and printed nothing; its own log has the reason."
        if sys.platform == "darwin":
            log += (" On macOS the sandboxed xLights can only read folders it has opened before: set SEQMAPPER_WORK"
                    " to a folder inside your show or fseq folder.")
    fseq = out_dir / (xsq.stem + ".fseq")
    ok = code == 0 and fseq.is_file()
    return RenderResult(ok, code, fseq if fseq.is_file() else None, time.monotonic() - start, log)


_CMP_ROW = re.compile(r"^\s+\d+\s+(\d+)/(\d+)\s+\d+-\d+\s+(.+?)\s*$")
_LOG = re.compile(r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")      # xLights log line start: "[2026-12-17 22:21:22"


def parse_cmp(text: str, sizes: dict[str, int] | None = None) -> dict[str, float]:
    """xLights --fseqcmp's per-model table -> {model: fraction of its channels that changed}.

    xLights may print a log line (a controller it cannot reach) into the middle of a row, cutting the model's name
    ("H[2026-12-17 ...] [curl] [error] ..."). Such a row goes to the one model not listed yet whose name starts
    with what is left and whose channel count matches.
    """
    out: dict[str, float] = {}
    cut: list[tuple[str, int, int]] = []
    in_table = False
    for line in text.splitlines():
        if line.startswith("Per-model differences"):
            in_table = True
            continue
        if not in_table:
            continue
        m = _CMP_ROW.match(line)
        if not m:
            continue
        diff, total, name = int(m.group(1)), int(m.group(2)), m.group(3)
        log = _LOG.search(name)
        if log:
            cut.append((name[:log.start()], diff, total))
        else:
            out[name] = diff / total if total else 0.0
    for start, diff, total in cut:
        fits = [n for n, c in (sizes or {}).items() if n not in out and n.startswith(start) and c == total]
        if len(fits) == 1:
            out[fits[0]] = diff / total if total else 0.0
    return out


def lit_models(xlights: Path, show_dir: Path, dark_fseq: Path, fseq: Path) -> dict[str, float]:
    """Model name -> fraction of its channels that ever differ from an all-dark render.

    Uses xLights' own --fseqcmp so channel ranges come from xLights, not from us.
    """
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(
        [str(xlights), "--fseqcmp", "-s", str(show_dir), str(dark_fseq), str(fseq)],
        capture_output=True, text=True, errors="replace", timeout=600, creationflags=flags,
    )
    from .layout import load_layout
    try:
        sizes = {m.name: 3 * m.nodes for m in load_layout(show_dir).models}
    except Exception:                           # the names that came through whole still count
        sizes = {}
    return parse_cmp(proc.stdout, sizes)
