export type Mapping = Record<string, string[]>;
export type Confidence = "high" | "medium" | "low";

export interface Target {
  name: string;
  kind: string;
  isGroup: boolean;
  members: string[];
  submodels: string[];
}

export interface Source {
  name: string;            // "Model" or "Model/Submodel"
  effects: number;
  parent: string | null;
}

export interface ChoiceInfo {
  source: string;
  confidence: Confidence;
  reason: string;
}

export interface Session {
  id: string;
  showDir: string;
  targets: Target[];
  sequence: null | {
    file: string;
    frameMs: number;
    durationS: number;
    media: string;
    timingTracks: string[];
    info: Record<string, string>;
    sources: Source[];
  };
  mapping: Mapping;
  choices: Record<string, ChoiceInfo[]>;
  hasVendorLayout: boolean;
  coverage: { models: number; reached: number; dark: string[]; shadows: string[] };
  unusedSources: string[];
  effects: { total: number; used: number };
  notes: string[];
  options: { straightMovers: boolean; ignore: string[] };
  edits: number;          // your changes to this song, kept in show_mapping.json
  render: {
    state: "idle" | "running" | "checking" | "done" | "failed";
    error: string;
    ok: boolean | null;
    seconds: number | null;
    fseq: string | null;
    logTail: string;
    lit: Record<string, number> | null;
  };
}

export interface Point {
  name: string;
  category: string;
  nodes: number;
  x: number;
  y: number;
  x2?: number;
  y2?: number;
  sources: string[];
  reachedBy?: string[];
  shadow?: boolean;
  lit?: number | null;
}

/** A prop as one SVG path: a dot for every light, or a small icon for a moving head. */
export interface Shape {
  name: string;
  d: string;
  kind: "lights" | "bulb" | "head";
}

export interface Drawing {
  width: number;
  height: number;
  shapes: Shape[];
}

export interface Shapes {
  user: Drawing;
  vendor: Drawing | null;
}

export interface Preview {
  user: Point[];
  vendor: Point[];
}

export interface Health {
  version: string;
  xlights: string | null;
}

export interface Defaults {
  showDir?: string;
  sequence?: string;
  xmap?: string;
}
