"""Read a vendor .xsq: which model rows carry effects, timing tracks, media."""
from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SourceElement:
    name: str
    layers: int
    effects: int                   # includes submodel / strand / node effects
    sub_rows: list[str] = field(default_factory=list)
    parts: dict[str, int] = field(default_factory=dict)     # submodel (or "Strand") -> its effects

    @property
    def own(self) -> int:
        """Effects on the whole model or group."""
        return self.effects - sum(self.parts.values())


@dataclass
class SequenceInfo:
    path: Path
    media_file: str
    frame_ms: int
    duration_s: float
    sources: list[SourceElement]
    timing_tracks: list[str]
    meta: dict[str, str] = field(default_factory=dict)      # the <head> tags: song, artist, author, comment...

    def rows(self) -> dict[str, int]:
        """Everything that can be mapped -> its effects: "Model" and "Model/Submodel"."""
        out: dict[str, int] = {}
        for s in self.sources:
            if s.own:
                out[s.name] = s.own
            out.update({f"{s.name}/{p}": n for p, n in s.parts.items()})
        return out


def _frame_ms(text: str | None) -> int:
    digits = "".join(ch for ch in (text or "") if ch.isdigit())
    return int(digits) if digits else 50


def _unescape(text: str) -> str:
    """Some vendors' files carry entities escaped more than once ("It&amp;amp;apos;s")."""
    for _ in range(4):
        plain = html.unescape(text)
        if plain == text:
            break
        text = plain
    return text


META_TAGS = ("song", "artist", "album", "author", "author-email", "author-website", "MusicURL", "comment", "version",
             "sequenceType")


def load_sequence(xsq: str | Path) -> SequenceInfo:
    xsq = Path(xsq)
    root = ET.parse(xsq).getroot()
    head = root.find("head")
    media = head.findtext("mediaFile", "") if head is not None else ""
    frame_ms = _frame_ms(head.findtext("sequenceTiming") if head is not None else None)
    try:
        duration = float(head.findtext("sequenceDuration", "0")) if head is not None else 0.0
    except ValueError:
        duration = 0.0

    sources: list[SourceElement] = []
    timing: list[str] = []
    effects_root = root.find("ElementEffects")
    for el in effects_root if effects_root is not None else []:
        name = el.get("name", "")
        if el.get("type") == "timing":
            timing.append(name)
            continue
        if el.get("type") != "model":
            continue
        count = sum(1 for _ in el.iter("Effect"))
        if count == 0:
            continue
        subs = [c.get("name", "") for c in el if c.tag == "SubModelEffectLayer" and c.get("name")]
        parts: dict[str, int] = {}
        for c in el:
            n = sum(1 for _ in c.iter("Effect")) if c.tag != "EffectLayer" else 0
            if n:
                key = c.get("name") or c.tag
                parts[key] = parts.get(key, 0) + n
        sources.append(SourceElement(name, len(el.findall("EffectLayer")), count, subs, parts))
    meta = {t: _unescape((head.findtext(t) or "").strip()) for t in META_TAGS} if head is not None else {}
    return SequenceInfo(xsq, media, frame_ms, duration, sources, timing, {k: v for k, v in meta.items() if v})
