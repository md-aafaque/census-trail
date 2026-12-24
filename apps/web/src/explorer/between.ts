/**
 * Years between censuses (F-02, ADR-0005; methodology "Interpolation").
 *
 * For a year that is not a census round, the explorer builds that year's values as one more
 * round of each variable, so every view reads it like a census:
 * - counts: geometric interpolation between the unit's own census years,
 *   P(t) = P0 · (P1 / P0) ^ ((t − y0) / (y1 − y0))
 * - density: the interpolated persons ÷ the census area (the same area at both censuses)
 * - sex ratio: interpolated females ÷ interpolated males × 1,000
 * - growth: the census figure of the interval that contains the year (a step, not interpolated)
 *
 * The interval is the one the census growth figure spans (the previous census with a figure).
 * Nothing is interpolated across a declared discontinuity, a change in the area covered, or a
 * missing figure; a missing census is bridged only with the flag "interpolated-gap".
 */
import { observation, type Note, type Observation, type ValuesDoc } from "./data";

/** Events that make a smooth curve between two censuses wrong. */
export interface Discontinuity {
  year: number;
  event: string;
}

export const DISCONTINUITIES: Discontinuity[] = [
  { year: 1918, event: "the 1918 influenza pandemic" },
  { year: 1947, event: "Partition (1947)" },
];

export const BETWEEN_NOTES: Record<string, Note> = {
  "pop-map.between.1918": {
    source: "pop-map",
    file: "",
    marker: null,
    summary:
      "Not interpolated: the 1918 influenza pandemic falls between the 1911 and 1921 censuses.",
    text: "Values between censuses are interpolated on a smooth curve. Between 1911 and 1921 that curve would hide the 1918 influenza pandemic, and India's population fell over these years, the only time it did between 1901 and 2011. So this site shows no values between these two censuses.",
  },
  "pop-map.between.1947": {
    source: "pop-map",
    file: "",
    marker: null,
    summary: "Not interpolated: Partition (1947) falls between the 1941 and 1951 censuses.",
    text: "Values between censuses are interpolated on a smooth curve. Partition in 1947 moved millions of people within these years, so a smooth curve would be wrong. This site shows no values between these two censuses.",
  },
  "pop-map.between.coverage": {
    source: "pop-map",
    file: "",
    marker: null,
    summary: "Not interpolated: the area the census covered changed between these censuses.",
    text: "The two censuses on either side of this year covered different areas, so the counts cannot be joined by a curve.",
  },
};

export const COUNT_VARS = ["pop.persons", "pop.males", "pop.females"] as const;
const DENSITY = "density.persons_per_km2";
const SEX_RATIO = "sex_ratio.females_per_1000_males";
const GROWTH = "growth.pct";
const GROWTH_VARS = ["growth.pct", "growth.annual_pct"];

/** How one unit's value at a year between censuses comes about. */
export type Span =
  | { kind: "census"; round: number } // the unit was counted in this very year
  | { kind: "interpolated"; r0: number; r1: number; y0: number; y1: number; gap: boolean }
  | { kind: "blocked"; note: string; r1: number }
  | { kind: "none" };

export function discontinuityIn(y0: number, y1: number): Discontinuity | undefined {
  return DISCONTINUITIES.find((d) => y0 < d.year && d.year < y1);
}

/** The census interval around `year` for one unit, from its persons and growth figures. */
export function spanAt(
  persons: ValuesDoc,
  growth: ValuesDoc | undefined,
  index: number,
  year: number,
): Span {
  const counted = persons.rounds
    .map((round) => ({ round, o: observation(persons, round, index) }))
    .filter((c) => c.o.status === "value" && c.o.value !== null);
  const exact = counted.find((c) => c.o.year === year);
  if (exact) return { kind: "census", round: exact.round };
  const next = counted.find((c) => c.o.year > year);
  if (!next) return { kind: "none" };
  const g = growth ? observation(growth, next.round, index) : null;
  const prev = [...counted].reverse().find((c) => c.o.year < year);
  if (!prev || !g || g.baseYear !== prev.o.year) return { kind: "none" };
  const y0 = prev.o.year;
  const y1 = next.o.year;
  const event = discontinuityIn(y0, y1);
  if (event) return { kind: "blocked", note: `pop-map.between.${event.year}`, r1: next.round };
  if (g.status !== "value" || g.flags.includes("coverage-change")) {
    return { kind: "blocked", note: "pop-map.between.coverage", r1: next.round };
  }
  return {
    kind: "interpolated",
    r0: prev.round,
    r1: next.round,
    y0,
    y1,
    gap: next.round - prev.round > 10,
  };
}

export function geometric(p0: number, p1: number, y0: number, y1: number, t: number): number {
  if (p0 === p1) return p0;
  if (p0 <= 0 || p1 <= 0) return NaN;
  return p0 * Math.pow(p1 / p0, (t - y0) / (y1 - y0));
}

type Block = ValuesDoc["byRound"][string];

interface Cell {
  value: number | null;
  status: Observation["status"];
  valueClass: string;
  base?: number | null;
  year: number;
  flags: string[];
  notes: string[];
  method: string | null;
  basis: number | null | "rule";
  interp?: { r0: number; r1: number; y0: number; y1: number };
  src?: number;
}

function toBlock(cells: Cell[], doc: ValuesDoc): Block {
  const block: Block = { class: "interpolated", v: cells.map((c) => c.value) };
  const put = <K extends keyof Block>(key: K, k: string, value: unknown) => {
    const map = (block[key] ?? {}) as Record<string, unknown>;
    map[k] = value;
    (block as unknown as Record<string, unknown>)[key] = map;
  };
  cells.forEach((c, i) => {
    const k = String(i);
    if (c.status !== "value") put("status", k, c.status);
    if (c.valueClass !== "interpolated") put("classX", k, c.valueClass);
    put("year", k, c.year);
    if (c.base !== undefined) put("base", k, c.base);
    if (c.flags.length) put("flags", k, c.flags);
    if (c.notes.length) put("notes", k, c.notes);
    if (c.method !== doc.method) put("method", k, c.method);
    if (c.basis !== "rule") put("basis", k, c.basis);
    if (c.interp) put("interp", k, c.interp);
    if (c.src !== undefined) put("src", k, c.src);
  });
  return block;
}

function copyOf(o: Observation, round: number): Cell {
  return { ...o, valueClass: o.valueClass ?? "observed", base: o.baseYear, src: round };
}

function empty(status: Observation["status"], year: number, notes: string[] = []): Cell {
  return {
    value: null,
    status,
    valueClass: "interpolated",
    year,
    flags: [],
    notes,
    method: null,
    basis: null,
  };
}

const uniq = (xs: string[]) => [...new Set(xs)];

/**
 * Every loaded variable at `year`, with that year added (or, at a census round, rebuilt) as a
 * round: units counted that year keep their census figures; a unit with no census that year is
 * bridged where it may be (Assam 1981). Unchanged while the persons or growth figures needed are
 * not loaded yet.
 */
export function docsAtYear(
  docs: Record<string, ValuesDoc>,
  year: number,
  areas: number[],
): Record<string, ValuesDoc> {
  const persons = docs["pop.persons"];
  const growth = docs[GROWTH];
  if (!persons || !growth) return docs;
  const n = persons.byRound[String(persons.rounds[0])].v.length;
  const spans = Array.from({ length: n }, (_, i) => spanAt(persons, growth, i, year));

  const countAt = (doc: ValuesDoc, i: number): Cell => {
    const s = spans[i];
    if (s.kind === "census") return copyOf(observation(doc, s.round, i), s.round);
    if (s.kind === "none") return empty("absent", year);
    if (s.kind === "blocked") return empty("not-applicable", year, [s.note]);
    const a = observation(doc, s.r0, i);
    const b = observation(doc, s.r1, i);
    const value = geometric(a.value as number, b.value as number, s.y0, s.y1, year);
    if (a.value === null || b.value === null || !Number.isFinite(value)) {
      return empty("not-applicable", year);
    }
    const estimate = a.valueClass === "source-estimated" || b.valueClass === "source-estimated";
    return {
      value,
      status: "value",
      valueClass: "interpolated",
      year,
      flags: uniq([
        ...a.flags,
        ...b.flags,
        ...(s.gap ? ["interpolated-gap"] : []),
        ...(estimate ? ["estimate-endpoint"] : []),
      ]),
      notes: uniq([...a.notes, ...b.notes, ...observation(growth, s.r1, i).notes]),
      method: "interpolation.geometric.v1",
      basis: null,
      interp: { r0: s.r0, r1: s.r1, y0: s.y0, y1: s.y1 },
    };
  };

  const out: Record<string, ValuesDoc> = { ...docs };
  const counts: Record<string, Cell[]> = {};
  for (const v of COUNT_VARS) {
    const doc = docs[v];
    if (!doc) continue;
    counts[v] = Array.from({ length: n }, (_, i) => countAt(doc, i));
    out[v] = { ...doc, byRound: { ...doc.byRound, [String(year)]: toBlock(counts[v], doc) } };
  }

  const density = docs[DENSITY];
  if (density) {
    const cells = counts["pop.persons"].map((p, i): Cell => {
      const s = spans[i];
      if (s.kind === "census") return copyOf(observation(density, s.round, i), s.round);
      if (p.status !== "value" || !p.interp) return { ...p, method: density.method };
      const a = observation(density, p.interp.r0, i);
      const b = observation(density, p.interp.r1, i);
      if (a.basis !== b.basis) return empty("not-applicable", year, ["pop-map.between.coverage"]);
      const area = a.basis === "rule" ? areas[i] : a.basis;
      if (!area) return empty("not-applicable", year);
      return {
        ...p,
        value: (p.value as number) / area,
        basis: a.basis,
        method: "interpolation.density.v1",
      };
    });
    out[DENSITY] = {
      ...density,
      byRound: { ...density.byRound, [String(year)]: toBlock(cells, density) },
    };
  }

  const ratio = docs[SEX_RATIO];
  if (ratio && counts["pop.females"] && counts["pop.males"]) {
    const cells = counts["pop.females"].map((f, i): Cell => {
      const s = spans[i];
      if (s.kind === "census") return copyOf(observation(ratio, s.round, i), s.round);
      const m = counts["pop.males"][i];
      if (f.status !== "value" || m.status !== "value" || !m.value)
        return { ...f, method: ratio.method };
      return {
        ...f,
        value: (1000 * (f.value as number)) / m.value,
        flags: uniq([...f.flags, ...m.flags]),
        method: "interpolation.sex_ratio.v1",
      };
    });
    out[SEX_RATIO] = {
      ...ratio,
      byRound: { ...ratio.byRound, [String(year)]: toBlock(cells, ratio) },
    };
  }

  // Growth is a step: the census interval that contains the year.
  for (const v of GROWTH_VARS) {
    const doc = docs[v];
    if (!doc) continue;
    const cells = spans.map((s, i): Cell => {
      if (s.kind === "census") return copyOf(observation(doc, s.round, i), s.round);
      if (s.kind === "none") return empty("absent", year);
      const r1 = s.r1;
      const o = observation(doc, r1, i);
      return { ...copyOf(o, r1), flags: uniq([...o.flags, "step"]) };
    });
    out[v] = { ...doc, byRound: { ...doc.byRound, [String(year)]: toBlock(cells, doc) } };
  }
  return out;
}

/** The interpolation details stored with a value at a year between censuses, if any. */
export function interpAt(doc: ValuesDoc, year: number, index: number) {
  const block = doc.byRound[String(year)];
  const k = String(index);
  return { interp: block?.interp?.[k], src: block?.src?.[k] };
}
