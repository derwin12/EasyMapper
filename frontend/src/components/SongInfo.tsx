import type { Session } from "../types";

type Seq = NonNullable<Session["sequence"]>;

const length = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const fileName = (p: string) => p.split(/[\\/]/).pop() ?? p;

/** What the vendor wrote in the sequence's header, so the song isn't only known by its file name. */
export function SongInfo({ seq }: { seq: Seq }) {
  const i = seq.info ?? {};
  const title = [i.song, i.artist].filter(Boolean).join(" · ") || fileName(seq.file);
  const site = i["author-website"];
  const rows: [string, React.ReactNode][] = [
    ["Album", i.album],
    ["Sequenced by", [i.author, i["author-email"]].filter(Boolean).join(", ")],
    ["Website", site && <a href={/^https?:/i.test(site) ? site : `https://${site}`} target="_blank" rel="noreferrer">{site}</a>],
    ["Length", `${length(seq.durationS)} at ${seq.frameMs} ms frames (${Math.round(1000 / Math.max(1, seq.frameMs))} fps)`],
    ["Made in", i.version && `xLights ${i.version}`],
    ["Audio", seq.media && fileName(seq.media)],
    ["Timing tracks", seq.timingTracks.join(", ")],
    ["Comment", i.comment],
    ["File", fileName(seq.file)],
  ];
  return (
    <section className="card">
      <h2>{title}</h2>
      <dl className="songinfo">
        {rows.filter(([, v]) => v).map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
