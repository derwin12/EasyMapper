"""HTTP API used by the browser UI. Local-only: it reads and writes paths on this machine."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import __version__, shapes
from .automap import _normaliser
from .config import LAYOUT_FILE, dev_defaults, find_xlights, is_xlights, save_setting, xlights_binary
from .layout import Layout
from .remap import normalize_mapping
from .session import Session, SessionStore
from .xmap import read_xmap, write_xmap

router = APIRouter(prefix="/api")
store = SessionStore()


class ShowIn(BaseModel):
    show_dir: str


class PathIn(BaseModel):
    path: str


class SaveIn(BaseModel):
    path: str = ""        # where to start the save dialog; "" lets the server suggest one


class AutoMapIn(BaseModel):
    straight_movers: bool | None = None
    ignore: list[str] | None = None


class MappingIn(BaseModel):
    mapping: dict[str, str | list[str]]


def error_context(path: str) -> str:
    """What the app was working on when a request failed: which sequence, which layout, which version.

    Written above the traceback in the log, and shown on the page, so a pasted error says what to reproduce.
    """
    import platform
    import re
    lines = [f"EasyMapper {__version__} on {platform.system()} {platform.release()}, Python {platform.python_version()}",
             f"Request: {path}"]
    xl = find_xlights()
    lines.append(f"xLights: {xl or 'not found'}")
    m = re.match(r"/api/sessions/([^/]+)", path)
    s = store.get(m[1]) if m else None
    if s is not None:
        lines.append(f"Show folder: {s.layout.show_dir}")
        if s.package is not None:
            pkg = s.package
            lines += [f"Sequence picked: {pkg.source}",
                      f"Sequence file: {pkg.xsq.name}",
                      f"Vendor layout: {pkg.vendor_layout.name if pkg.vendor_layout else 'none in the package'}"]
        else:
            lines.append("Sequence: none loaded yet")
    return "\n".join(lines)


def _session(sid: str) -> Session:
    s = store.get(sid)
    if s is None:
        raise HTTPException(404, "No such session")
    return s


def _summary(s: Session) -> dict:
    seq = s.sequence
    job = s.render
    reaching = s.reaching()
    shadows = s.shadows
    used = {x for v in s.mapping.values() for x in v}
    rows = seq.rows() if seq else {}
    return {
        "id": s.id,
        "showDir": str(s.layout.show_dir),
        "targets": [
            {"name": t.name, "kind": t.kind, "isGroup": t.is_group, "members": t.members, "submodels": t.submodels}
            for t in s.layout.targets.values()
        ],
        "sequence": None if seq is None else {
            "file": str(s.package.source),
            "frameMs": seq.frame_ms,
            "durationS": seq.duration_s,
            "media": seq.media_file,
            "timingTracks": seq.timing_tracks,
            "info": seq.meta,
            "sources": [
                {"name": n, "effects": e, "parent": n.partition("/")[0] if n not in names else None}
                for names in [{x.name for x in seq.sources}] for n, e in rows.items()
            ],
        },
        "mapping": s.mapping,
        "choices": {
            t: [{"source": c.source, "confidence": c.confidence, "reason": c.reason} for c in cs]
            for t, cs in s.choices.items()
        },
        "hasVendorLayout": s.vendor is not None,
        "coverage": {
            "models": len(reaching) - len(shadows),
            "reached": sum(1 for m, r in reaching.items() if r and m not in shadows),
            "dark": sorted(m for m, r in reaching.items() if not r and m not in shadows
                           and s.layout.targets[m].category not in ("image",)),
            "shadows": sorted(shadows),
        },
        "unusedSources": [n for n in rows if n not in used],
        "effects": {"total": sum(rows.values()), "used": sum(e for n, e in rows.items() if n in used)},
        "notes": s.notes,
        "options": {"straightMovers": s.straight_movers, "ignore": s.ignore},
        "edits": len(s.edits) + len(s.ignore),            # changes kept for this song in show_mapping.json
        "render": {
            "state": job.state,
            "error": job.error,
            "ok": job.result.ok if job.result else None,
            "seconds": round(job.result.seconds, 1) if job.result else None,
            "fseq": str(job.result.fseq) if job.result and job.result.fseq else None,
            "logTail": job.result.log[-4000:] if job.result else "",
            "lit": job.lit,
        },
    }


@router.get("/health")
def health() -> dict:
    xl = find_xlights()
    return {"version": __version__, "xlights": str(xl) if xl else None}


@router.put("/xlights")
def set_xlights(body: PathIn) -> dict:
    """Remember where xLights is (picked with Find xLights…)."""
    if not is_xlights(body.path):
        raise HTTPException(400, f"Not xLights: {body.path}")
    save_setting("xlights", str(xlights_binary(body.path)))
    return health()


class PickIn(BaseModel):
    kind: str = "sequence"           # or "folder", or "xlights" (the xLights program)
    start: str = ""


@router.post("/pick")
def pick_path(body: PickIn) -> dict:
    """Show the system file picker on this machine and return the chosen path ("" if cancelled)."""
    from .picker import pick
    try:
        return {"path": pick(body.kind, body.start)}
    except Exception as e:                      # no desktop (a server or container): type the path instead
        raise HTTPException(501, f"Cannot open a file picker here ({e}); type the path instead")


@router.get("/defaults")
def defaults() -> dict:
    return dev_defaults()


@router.post("/sessions")
def create_session(body: ShowIn) -> dict:
    try:
        return _summary(store.create(body.show_dir))
    except FileNotFoundError as e:
        raise HTTPException(400, str(e))


@router.get("/sessions/{sid}")
def get_session(sid: str) -> dict:
    return _summary(_session(sid))


@router.post("/sessions/{sid}/sequence")
def load_sequence(sid: str, body: PathIn) -> dict:
    s = _session(sid)
    try:
        s.load_sequence(body.path)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, str(e))
    return _summary(s)


@router.post("/sessions/{sid}/automap")
def automap(sid: str, body: AutoMapIn | None = None) -> dict:
    s = _session(sid)
    if body and body.straight_movers is not None:
        s.straight_movers = body.straight_movers
    if body and body.ignore is not None:
        s.ignore = body.ignore
    if s.sequence is None:
        raise HTTPException(400, "Load a sequence first")
    s.run_automap()
    return _summary(s)


@router.put("/sessions/{sid}/mapping")
def set_mapping(sid: str, body: MappingIn) -> dict:
    s = _session(sid)
    mapping = normalize_mapping(body.mapping)
    unknown = [t for t in mapping if not s.layout.knows(t)]
    if unknown:
        raise HTTPException(400, f"Not in your layout: {unknown}")
    s.set_mapping(mapping)
    return _summary(s)


@router.post("/sessions/{sid}/xmap/load")
def load_xmap(sid: str, body: PathIn) -> dict:
    s = _session(sid)
    try:
        loaded = read_xmap(body.path)
    except (OSError, ValueError) as e:
        raise HTTPException(400, str(e))
    known = set(s.sequence.rows()) if s.sequence else set()
    s.set_mapping({**s.mapping, **{t: [x for x in v if x in known] for t, v in loaded.items() if s.layout.knows(t)}})
    return _summary(s)


@router.delete("/sessions/{sid}/edits")
def forget_edits(sid: str) -> dict:
    """Drop the changes kept for this song and auto map again."""
    s = _session(sid)
    if s.sequence is None:
        raise HTTPException(400, "Load a sequence first")
    s.forget_edits()
    return _summary(s)


@router.get("/sessions/{sid}/xmap")
def download_xmap(sid: str) -> FileResponse:
    s = _session(sid)
    path = s.dir / "mapping.xmap"
    write_xmap(s.mapping, path)
    return FileResponse(path, filename="mapping.xmap")


@router.post("/sessions/{sid}/xmap/save")
def save_xmap(sid: str, body: SaveIn) -> dict:
    """Show the system Save dialog and write the .xmap where the user picks (never a silent Downloads drop)."""
    s = _session(sid)
    from .picker import pick_save
    suggested = body.path or str(s.layout.show_dir / f"{Path(s.song).stem or 'mapping'}.xmap")
    try:
        dest = pick_save(suggested)
    except Exception as e:
        raise HTTPException(501, f"Cannot open a save dialog here ({e}); type a path and use Load .xmap instead")
    if not dest:
        return {"path": None}
    write_xmap(s.mapping, dest)
    return {"path": dest}


@router.post("/sessions/{sid}/render")
def render(sid: str) -> dict:
    s = _session(sid)
    try:
        s.start_render()
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return _summary(s)


@router.get("/sessions/{sid}/download/{kind}")
def download(sid: str, kind: str) -> FileResponse:
    s = _session(sid)
    job = s.render
    path: Path | None = None
    if kind == "fseq" and job.result and job.result.fseq:
        path = job.result.fseq
    elif kind == "xsq" and job.xsq:
        path = job.xsq
    if path is None or not path.is_file():
        raise HTTPException(404, "Nothing rendered yet")
    return FileResponse(path, filename=path.name)


def _points(layout: Layout, names: list[str], extra) -> list[dict]:
    norm, _ = _normaliser(layout)
    out = []
    for n in names:
        t = layout.targets[n]
        if t.is_group or t.category == "image":
            continue
        x, y = norm(t.x, t.y)
        item = {"name": n, "category": t.category, "nodes": t.nodes, "x": round(x, 4), "y": round(y, 4)}
        if t.x2 is not None and t.y2 is not None and (t.x2 or t.y2):
            ex, ey = norm(t.x + t.x2, t.y + t.y2)
            item["x2"], item["y2"] = round(ex, 4), round(ey, 4)
        item.update(extra(n))
        out.append(item)
    return out


@router.get("/sessions/{sid}/shapes")
def layout_shapes(sid: str) -> dict:
    """Every light of both layouts, drawn front on. Does not change with the mapping, so the browser asks once."""
    s = _session(sid)
    vendor, _ = s._vendor_files()
    return {"user": shapes.draw(s.layout.show_dir / LAYOUT_FILE), "vendor": shapes.draw(vendor) if vendor else None}


@router.get("/sessions/{sid}/preview")
def preview(sid: str) -> dict:
    """Both layouts as normalised points, tagged with the vendor rows that reach each prop."""
    s = _session(sid)
    reaching = s.reaching()
    shadows = s.shadows
    lit = s.render.lit

    def user_extra(n: str) -> dict:
        sources: list[str] = []
        for t in sorted(reaching.get(n, []), key=lambda t: len(s.layout.leaves_of(t))):
            for src in s.mapping.get(t, []):
                if src not in sources:
                    sources.append(src)
        return {
            "reachedBy": reaching.get(n, []),
            "sources": sources,
            "shadow": n in shadows,
            "lit": None if lit is None else round(lit.get(n, 0.0), 3),
        }

    vendor_points: list[dict] = []
    if s.vendor is not None and s.sequence is not None:
        rows = list(s.sequence.rows())
        in_rows: dict[str, list[str]] = {}
        for r in rows:
            for leaf in s.vendor.leaves_of(r):
                in_rows.setdefault(leaf, []).append(r)
        for leaf in in_rows:
            in_rows[leaf].sort(key=lambda r: len(s.vendor.leaves_of(r)))
        vendor_points = _points(s.vendor, list(s.vendor.targets), lambda n: {"sources": in_rows.get(n, [])})

    return {
        "user": _points(s.layout, list(s.layout.targets), user_extra),
        "vendor": vendor_points,
    }
