import { useMemo, useRef, useState } from "react";
import type { Mapping, Target } from "../types";

type Kind = "all" | "group" | "prop" | "part";
interface Option { name: string; kind: Kind; label: string }

interface Props {
  targets: Target[];
  mapping: Mapping;
  taken: string[];
  onPick: (target: string) => void;
}

const MAX = 80;

/** "+ add" with a filtered list: every typed word must appear in the name, narrowed by kind. */
export function AddTarget({ targets, mapping, taken, onPick }: Props) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<Kind>("all");
  const [onlyEmpty, setOnlyEmpty] = useState(false);
  const [cursor, setCursor] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  // Built and filtered only while this row's list is open: the table has a box per row and re-renders on every hover.
  const options = useMemo<Option[]>(
    () => open ? [
      ...targets.map((t) => ({ name: t.name, kind: (t.isGroup ? "group" : "prop") as Kind, label: t.isGroup ? "Group" : t.kind })),
      ...targets.flatMap((t) => t.submodels.map((s) => ({ name: `${t.name}/${s}`, kind: "part" as Kind, label: "Submodel" }))),
    ] : [],
    [targets, open],
  );

  const hits = useMemo(() => {
    const words = text.toLowerCase().split(/\s+/).filter(Boolean);
    return options.filter(
      (o) =>
        (kind === "all" || o.kind === kind) &&
        !taken.includes(o.name) &&
        (!onlyEmpty || !(mapping[o.name]?.length)) &&
        words.every((w) => o.name.toLowerCase().includes(w)),
    );
  }, [options, text, kind, taken, onlyEmpty, mapping]);
  const shown = hits.slice(0, MAX);

  const pick = (name: string) => {
    onPick(name);
    setText("");
    setCursor(0);
  };

  return (
    <div
      className="addtarget"
      ref={box}
      onBlur={(e) => {
        if (!box.current?.contains(e.relatedTarget as Node)) setOpen(false);
      }}
    >
      <input
        className="add"
        placeholder="+ add"
        value={text}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setText(e.target.value);
          setCursor(0);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setCursor((c) => Math.min(c + 1, shown.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setCursor((c) => Math.max(c - 1, 0)); }
          else if (e.key === "Enter" && shown[cursor]) { e.preventDefault(); pick(shown[cursor].name); }
          else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && (
        <div className="addlist" tabIndex={-1}>
          <div className="addkinds">
            {(["all", "group", "prop", "part"] as Kind[]).map((k) => (
              <button key={k} className={kind === k ? "on" : ""} onMouseDown={(e) => e.preventDefault()} onClick={() => { setKind(k); setCursor(0); }}>
                {{ all: "All", group: "Groups", prop: "Props", part: "Submodels" }[k]}
              </button>
            ))}
            <label className="muted check" onMouseDown={(e) => e.preventDefault()}>
              <input type="checkbox" checked={onlyEmpty} onChange={(e) => setOnlyEmpty(e.target.checked)} /> Only empty
            </label>
          </div>
          {shown.map((o, i) => (
            <div
              key={o.name}
              className={"addopt" + (i === cursor ? " cur" : "")}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setCursor(i)}
              onClick={() => pick(o.name)}
            >
              <span>{o.name}</span>
              <span className="muted">{o.label}</span>
            </div>
          ))}
          <div className="muted addcount">
            {hits.length === 0 ? "No match" : hits.length > MAX ? `${MAX} of ${hits.length}: type more to narrow` : `${hits.length} match${hits.length === 1 ? "" : "es"}`}
          </div>
        </div>
      )}
    </div>
  );
}
