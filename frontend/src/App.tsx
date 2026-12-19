import { useEffect, useState } from "react";
import { api } from "./api";
import { CoverageMap } from "./components/CoverageMap";
import { MappingTable } from "./components/MappingTable";
import { SongInfo } from "./components/SongInfo";
import type { Health, Mapping, Preview, Session, Shapes } from "./types";

const NAME = document.title;        // set in index.html
const BRAND = /^(.[^A-Z]*)(.*)$/.exec(NAME) ?? ["", NAME, ""];   // "EasyMapper" -> "Easy" + "Mapper"

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [shapes, setShapes] = useState<Shapes | null>(null);
  const [showDir, setShowDir] = useState("");
  const [seqPath, setSeqPath] = useState("");
  const [xmapPath, setXmapPath] = useState("");
  const [highlight, setHighlight] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [saved, setSaved] = useState("");

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(String(e)));
    api.defaults().then((d) => {
      setShowDir(d.showDir ?? localStorage.getItem("showDir") ?? "");
      setSeqPath(d.sequence ?? "");
      setXmapPath(d.xmap ?? "");
    }).catch(() => setShowDir(localStorage.getItem("showDir") ?? ""));
  }, []);

  // Poll while a render runs.
  const running = session?.render.state === "running" || session?.render.state === "checking";
  useEffect(() => {
    if (!running || !session) return;
    const t = setInterval(() => api.get(session.id).then(setSession).catch(() => {}), 1000);
    return () => clearInterval(t);
  }, [session?.id, running]);

  // Refresh the map whenever the mapping or render result changes.
  useEffect(() => {
    if (!session?.sequence) return setPreview(null);
    api.preview(session.id).then(setPreview).catch(() => {});
  }, [session?.id, session?.mapping, session?.render.lit, session?.sequence]);

  // The drawings only depend on the two layouts.
  useEffect(() => {
    setShapes(null);
    if (!session?.sequence) return;
    let current = true;
    api.shapes(session.id).then((s) => { if (current) setShapes(s); }).catch((e) => setError(String(e.message ?? e)));
    return () => { current = false; };
  }, [session?.id, session?.sequence?.file]);

  const run = async (label: string, fn: () => Promise<Session | void>) => {
    setError("");
    setBusy(label);
    try {
      const s = await fn();
      if (s) setSession(s);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  };

  // The picker opens on this computer (the server is local) and may sit behind the browser until it gets focus.
  // xLights in an unusual folder: pick its xLights.exe once, the app remembers it.
  const findXlights = async () => {
    setError("");
    setBusy("Find xLights…");
    try {
      const { path } = await api.pick("xlights", health?.xlights || "C:\\Program Files");
      if (path) setHealth(await api.setXlights(path));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  };

  const browse = async (kind: "sequence" | "folder") => {
    setError("");
    setBusy(kind === "folder" ? "Pick your show folder…" : "Pick a vendor sequence…");
    try {
      const { path } = await api.pick(kind, kind === "folder" ? showDir : seqPath || showDir);
      setBusy("");
      if (!path) return;
      const show = kind === "folder" ? path : showDir;
      const seq = kind === "folder" ? seqPath : path;
      (kind === "folder" ? setShowDir : setSeqPath)(path);
      if (show.trim() && seq.trim()) await mapSong(show, seq);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy("");
    }
  };

  // Map = open the show folder (again only when it changed), unpack the sequence and auto map it.
  const mapSong = (show = showDir, seq = seqPath) =>
    run("Opening…", async () => {
      localStorage.setItem("showDir", show.trim());
      let s = session;
      if (!s || s.showDir !== show.trim()) {
        s = await api.createSession(show.trim());
        setSession(s);
      }
      setBusy("Unpacking sequence…");
      s = await api.loadSequence(s.id, seq.trim());
      setSession(s);
      setBusy("Auto mapping…");
      return api.automap(s.id);
    });

  const setIgnored = (source: string, ignored: boolean) => {
    const now = session!.options.ignore.filter((s) => s !== source);
    run("Auto mapping…", () => api.automap(session!.id, { ignore: ignored ? [...now, source] : now }));
  };

  const setMapping = (m: Mapping) => session && run("", () => api.setMapping(session.id, m));

  // The system's own Save As dialog, so the file lands where the user picks, not a silent Downloads drop.
  const saveXmap = () => run("Saving .xmap…", async () => {
    setSaved("");
    const { path } = await api.saveXmap(session!.id);
    if (path) setSaved(`Saved ${path}`);
  });

  const r = session?.render;
  const seq = session?.sequence;
  const low = session ? Object.values(session.choices).flat().filter((c) => c.confidence === "low").length : 0;
  const litCount = r?.lit ? Object.values(r.lit).filter((v) => v > 0).length : null;

  return (
    <main>
      <header>
        <div className="brand">{BRAND[1]}<span>{BRAND[2]}</span>{health && <small className="version">v{health.version}</small>}</div>
        <span className="muted small">
          {health === null ? "…" : health.xlights ? `xLights: ${health.xlights}` : "xLights not found"}
          {health && (
            <button className="link" disabled={!!busy} onClick={findXlights}>
              {health.xlights ? "Change…" : "Find xLights…"}
            </button>
          )}
        </span>
      </header>

      {health && !health.xlights && (
        <div className="notice">
          <span>
            xLights wasn't found. Mapping and saving an .xmap work without it; rendering the .fseq here needs xLights.
          </span>
          <button className="primary" disabled={!!busy} onClick={findXlights}>Find xLights…</button>
        </div>
      )}

      {error && <div className="error">{error}</div>}

      <section className="card">
        <div className="grid2">
          <label>
            <span>Vendor sequence (.xsqz / .zip / .xsq)</span>
            <span className="row tight">
              <input className="path grow" value={seqPath} onChange={(e) => setSeqPath(e.target.value)} placeholder="C:\\Downloads\\Song.xsqz" />
              <button disabled={!!busy} onClick={() => browse("sequence")}>Browse…</button>
            </span>
          </label>
          <label>
            <span>Your show folder</span>
            <span className="row tight">
              <input className="path grow" value={showDir} onChange={(e) => setShowDir(e.target.value)} placeholder="E:\\MyShow" />
              <button disabled={!!busy} onClick={() => browse("folder")}>Browse…</button>
            </span>
          </label>
        </div>
        <div className="row">
          <button className="primary" disabled={!!busy || !showDir.trim() || !seqPath.trim()} onClick={() => mapSong()}>
            Map
          </button>
          {busy && <span className="muted">{busy}</span>}
        </div>
      </section>

      {session && seq && (
        <>
          <SongInfo seq={seq} />
          <section className="stats">
            <div><b>{session.coverage.reached}</b> / {session.coverage.models}<span>of your models get effects</span></div>
            <div><b>{Math.round((100 * session.effects.used) / Math.max(1, session.effects.total))}%</b><span>of vendor effects used</span></div>
            <div><b>{seq.sources.length - session.unusedSources.length}</b> / {seq.sources.length}<span>vendor rows used</span></div>
            <div className={low ? "warn" : ""}><b>{low}</b><span>low-confidence picks to review</span></div>
            <div><b>{session.coverage.shadows.length}</b><span>shadow or inactive models skipped</span></div>
            {litCount !== null && <div><b>{litCount}</b><span>models lit in the render</span></div>}
          </section>

          <section className="card wide">
            <div className="row spread">
              <h2>Where things go</h2>
              <span className="muted small">
                {session.hasVendorLayout ? "Every light of every prop, from the front. Colour = vendor row. Grey = gets nothing." : "This sequence has no vendor layout, so only your layout is shown."}
              </span>
            </div>
            {preview && shapes && (
              <div className="maps">
                {shapes.vendor && (
                  <CoverageMap title="Vendor layout" drawing={shapes.vendor} points={preview.vendor} highlight={highlight} onHighlight={setHighlight} />
                )}
                <CoverageMap title="Your layout" drawing={shapes.user} points={preview.user} highlight={highlight} onHighlight={setHighlight} showLit={!!r?.lit} />
              </div>
            )}
          </section>

          <section className="card">
            <div className="row spread">
              <h2>Mapping</h2>
              <div className="row">
                <button disabled={!!busy} onClick={() => run("Auto mapping…", () => api.automap(session.id))}>Auto map</button>
                <label className="muted check" title="Head 1 to head 1, dimmers to dimmers, without converting channels. Pan, tilt and colour can be wrong when the channel order differs.">
                  <input type="checkbox" disabled={!!busy} checked={session.options.straightMovers}
                    onChange={(e) => { const on = e.target.checked; run("Auto mapping…", () => api.automap(session.id, { straight_movers: on })); }} /> Moving heads straight across
                </label>
                <button disabled={!!busy} onClick={() => setMapping({})}>Clear</button>
                {session.edits > 0 && (
                  <span className="muted small" title="Kept in show_mapping.json in your show folder and laid over auto map whenever you open this song again">
                    {session.edits} change{session.edits === 1 ? "" : "s"} kept for this song{" "}
                    <button className="link" disabled={!!busy} onClick={() => run("Auto mapping…", () => api.forgetEdits(session.id))}>Forget</button>
                  </span>
                )}
                <input className="path small-input" value={xmapPath} onChange={(e) => setXmapPath(e.target.value)} placeholder=".xmap path" />
                <button disabled={!!busy || !xmapPath} onClick={() => run("Loading .xmap…", () => api.loadXmap(session.id, xmapPath.trim()))}>Load .xmap</button>
                <button disabled={!!busy} onClick={saveXmap}>Save .xmap…</button>
              </div>
            </div>
            {saved && <p className="muted small">{saved}</p>}
            <MappingTable
              sources={seq.sources}
              targets={session.targets}
              mapping={session.mapping}
              choices={session.choices}
              highlight={highlight}
              onHighlight={setHighlight}
              onChange={setMapping}
              ignored={session.options.ignore}
              onIgnore={setIgnored}
            />
            {session.notes.length > 0 && (
              <details>
                <summary>Notes from auto map ({session.notes.length})</summary>
                <ul className="muted small">{session.notes.map((n) => <li key={n}>{n}</li>)}</ul>
              </details>
            )}
            {session.coverage.dark.length > 0 && (
              <p className="muted small">
                Gets nothing: {session.coverage.dark.join(", ")}
              </p>
            )}
          </section>

          {r && (
            <section className="card">
              <h2>Render</h2>
              <p className="muted small">
                xLights plays the mapped sequence on your layout and saves a .fseq you can download. It also checks which
                mapped props stayed dark.
              </p>
              <div className="row">
                <button className="primary"
                  disabled={!!busy || running || Object.keys(session.mapping).length === 0}
                  onClick={() => run("", () => api.render(session.id))}>
                  {r.state === "running" ? "Rendering…" : r.state === "checking" ? "Checking what lit…" : "Render with xLights"}
                </button>
                {r.state === "done" && (
                  <>
                    <span>Done in {r.seconds}s</span>
                    <a className="button" href={api.downloadUrl(session.id, "fseq")}>Download .fseq</a>
                    <a className="button" href={api.downloadUrl(session.id, "xsq")}>Download mapped .xsq</a>
                  </>
                )}
                {r.state === "failed" && <span className="error-text">Render failed {r.error}</span>}
              </div>
              {r.lit && (
                <p className="muted small">
                  Blinking red on the map = mapped but stayed dark in the render (worth a look).
                </p>
              )}
              {r.logTail && (
                <details>
                  <summary>xLights log</summary>
                  <pre>{r.logTail}</pre>
                </details>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}
