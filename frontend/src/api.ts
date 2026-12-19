import type { Defaults, Health, Mapping, Preview, Session, Shapes } from "./types";

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof detail.detail === "string" ? detail.detail : JSON.stringify(detail.detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => call<Health>("GET", "/api/health"),
  setXlights: (path: string) => call<Health>("PUT", "/api/xlights", { path }),
  pick: (kind: "sequence" | "folder" | "xlights", start: string) => call<{ path: string }>("POST", "/api/pick", { kind, start }),
  defaults: () => call<Defaults>("GET", "/api/defaults"),
  createSession: (showDir: string) => call<Session>("POST", "/api/sessions", { show_dir: showDir }),
  get: (id: string) => call<Session>("GET", `/api/sessions/${id}`),
  loadSequence: (id: string, path: string) => call<Session>("POST", `/api/sessions/${id}/sequence`, { path }),
  automap: (id: string, options?: { straight_movers?: boolean; ignore?: string[] }) =>
    call<Session>("POST", `/api/sessions/${id}/automap`, options ?? {}),
  forgetEdits: (id: string) => call<Session>("DELETE", `/api/sessions/${id}/edits`),
  setMapping: (id: string, mapping: Mapping) => call<Session>("PUT", `/api/sessions/${id}/mapping`, { mapping }),
  loadXmap: (id: string, path: string) => call<Session>("POST", `/api/sessions/${id}/xmap/load`, { path }),
  render: (id: string) => call<Session>("POST", `/api/sessions/${id}/render`),
  preview: (id: string) => call<Preview>("GET", `/api/sessions/${id}/preview`),
  shapes: (id: string) => call<Shapes>("GET", `/api/sessions/${id}/shapes`),
  saveXmap: (id: string) => call<{ path: string | null }>("POST", `/api/sessions/${id}/xmap/save`, { path: "" }),
  downloadUrl: (id: string, kind: "fseq" | "xsq") => `/api/sessions/${id}/download/${kind}`,
};
