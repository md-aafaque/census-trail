/**
 * The india-web bundle, as written by `popmap bundle india-web`, and how to read it.
 *
 * Values are columnar: one array per variable and census round, aligned with the unit order in
 * units.json, plus sparse exceptions. `observation()` reads them back exactly as the pipeline's
 * own decoder does (check V-WEB-3 proves that decoder against every published observation).
 */

export const DATA_BASE = "/data/india-web";
/** The detailed shapes, and the coarser overview drawn first (bundle 0.2.0 and later). */
export const DETAIL_FILE = "geo.topo.json";
export const OVERVIEW_FILE = "geo-overview.topo.json";
/** What the first view needs, besides the values of the layer shown. */
export const FIRST_VIEW_FILES = [
  "manifest.json",
  "units.json",
  "notes.json",
  "sources.json",
  OVERVIEW_FILE,
] as const;

export interface Manifest {
  bundle: string;
  version: string;
  code: string;
  rounds: number[];
  variables: string[];
  units: number;
  geometry: {
    file: string;
    claims: string[];
    maxZoom: number;
    simplifyMetres: number;
    overview: { file: string; simplifyMetres: number };
  };
  attribution: { boundaries: string; approximateNote: string; land: string };
  files: Record<string, { sha256: string; bytes: number; gzipBytes: number }>;
}

export type Level = "country" | "state" | "district";

export interface Unit {
  id: string;
  level: Level;
  name: string;
  parent: string | null;
  stateCode: string;
  districtCode?: string;
  /** Census area used for density (km²). */
  areaKm2: number;
  areaKm2Published: number;
  /** Row of this unit in census Table A-1. */
  areaRow: number;
  /** The 2011 density the census prints in Table A-1 (bundle 0.3.0 and later). */
  densityPublished?: number;
  /** Other spellings of the name, for search (bundle 0.3.0 and later). */
  altNames?: string[];
  notes: string[];
  label?: [number, number];
  /** Area of the drawn (approximate) shape, and how far it is from the census area. */
  shapeKm2?: number;
  shapeDeviationPct?: number;
}

export type Status = "value" | "not-available" | "not-applicable" | "absent";

interface RoundBlock {
  class: string;
  v: (number | null)[];
  status?: Record<string, string>;
  classX?: Record<string, string>;
  year?: Record<string, number>;
  base?: Record<string, number | null>;
  flags?: Record<string, string[]>;
  notes?: Record<string, string[]>;
  method?: Record<string, string | null>;
  basis?: Record<string, number | null>;
  /** Only at a year between censuses (between.ts): the censuses a value comes from. */
  interp?: Record<string, { r0: number; r1: number; y0: number; y1: number }>;
  /** Only at a year between censuses: the census round a copied figure belongs to. */
  src?: Record<string, number>;
}

export interface ValuesDoc {
  var: string;
  derived: boolean;
  method: string | null;
  hasBase: boolean;
  basisRule: "unit-area" | "males" | "persons-at-base-year" | null;
  rounds: number[];
  byRound: Record<string, RoundBlock>;
}

export interface Observation {
  value: number | null;
  status: Status;
  valueClass: string | null;
  /** The year the census actually counted (may differ from the round, e.g. Goa in 1950). */
  year: number;
  baseYear: number | null;
  flags: string[];
  notes: string[];
  method: string | null;
  /** The denominator, or "rule" when it follows from the variable's basis rule. */
  basis: number | null | "rule";
}

export interface Note {
  source: string;
  file: string;
  marker: string | null;
  text: string;
  summary: string;
}

export interface SourceFile {
  name: string;
  sha256: string;
  officialUrl: string;
  archiveUrl: string | null;
  route: "official" | "internet-archive";
  retrievedAt: string;
  area?: string;
}

export interface Source {
  title: string;
  publisher: string;
  licence: string;
  census?: string;
  columns?: Record<string, string>;
  files?: Record<string, SourceFile>;
  use?: string;
}

export interface Locators {
  "census-in-a02": Record<string, { file: string; rows: Record<string, number> }>;
}

/** Read one unit's observation for a variable and census round. */
export function observation(doc: ValuesDoc, round: number, index: number): Observation {
  const block = doc.byRound[String(round)];
  const key = String(index);
  if (!block) {
    return absent(round);
  }
  const status = (block.status?.[key] ?? "value") as Status;
  if (status === "absent") return absent(round);
  const bases = block.base ?? {};
  return {
    value: block.v[index] ?? null,
    status,
    valueClass: block.classX?.[key] ?? block.class,
    year: block.year?.[key] ?? round,
    baseYear: key in bases ? (bases[key] ?? null) : doc.hasBase ? round - 10 : null,
    flags: block.flags?.[key] ?? [],
    notes: block.notes?.[key] ?? [],
    method: block.method && key in block.method ? (block.method[key] ?? null) : doc.method,
    basis: block.basis && key in block.basis ? (block.basis[key] ?? null) : "rule",
  };
}

function absent(round: number): Observation {
  return {
    value: null,
    status: "absent",
    valueClass: null,
    year: round,
    baseYear: null,
    flags: [],
    notes: [],
    method: null,
    basis: null,
  };
}

declare global {
  interface Window {
    /** Downloads the page started while its HTML was parsed (early-data.ts), by path. */
    __popmapEarly?: Record<string, Promise<unknown>>;
  }
}

/** A download the page already started for this path, if any; each is used once. */
function takeEarly(path: string): Promise<unknown> | undefined {
  const early = typeof window === "undefined" ? undefined : window.__popmapEarly;
  const started = early?.[path];
  if (early && started) delete early[path];
  return started;
}

export async function fetchJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const early = takeEarly(path);
  if (early) return (await early) as T;
  const response = await fetch(`${DATA_BASE}/${path}`, { signal });
  if (!response.ok) throw new Error(`Could not load ${path} (HTTP ${response.status})`);
  return (await response.json()) as T;
}

export function valuesPath(varId: string): string {
  return `values/${varId}.json`;
}
