/**
 * Compare two censuses (F-03): the change map. Built from the census counts as one more values
 * document, so the map, legend, table, tooltip and place panel read it like any variable.
 *
 * - Population (and density, which on the same area changes exactly as population does): the
 *   average change per year between the two censuses, ((P_B / P_A) ^ (1 / years) − 1) × 100,
 *   coloured on the growth-per-year scale so that spans of any length compare. The total change
 *   (%, and in people) goes with it.
 * - Sex ratio: the change in females per 1,000 males, per ten years.
 *
 * No figure where either census has none for the place, or where the area covered changed
 * anywhere between the two (the counts would not be comparable).
 */
import { observation, type Note, type Observation, type ValuesDoc } from "./data";

export const CHANGE_PERSONS = "change.persons_annual_pct";
export const CHANGE_SEX_RATIO = "change.sex_ratio_per_decade";

/** The change variable for a layer's variable, or null when the layer has none (growth). */
export function changeVar(varId: string): string | null {
  if (varId === "pop.persons" || varId === "density.persons_per_km2") return CHANGE_PERSONS;
  if (varId === "sex_ratio.females_per_1000_males") return CHANGE_SEX_RATIO;
  return null;
}

/** What a change value is made of, for the tooltip, table, panel and provenance. */
export interface ChangeParts {
  from: number;
  to: number;
  yearFrom: number;
  yearTo: number;
  valueFrom: number;
  valueTo: number;
}

export const COMPARE_NOTE = "pop-map.compare.coverage";

export const COMPARE_NOTES: Record<string, Note> = {
  [COMPARE_NOTE]: {
    source: "pop-map",
    file: "",
    marker: null,
    summary: "No change figure: the area the census covered changed between these two censuses.",
    text: "Between the two censuses compared, the area the census covered here changed, so the two counts are not comparable and this site works out no change between them.",
  },
};

/** True when the area covered stayed the same over every census interval from A to B. */
function comparable(growth: ValuesDoc, index: number, from: number, to: number): boolean {
  return growth.rounds
    .filter((r) => r > from && r <= to)
    .every((r) => {
      const g = observation(growth, r, index);
      if (g.status === "absent") return true;
      return g.status === "value" && !g.flags.includes("coverage-change");
    });
}

/** The change document for `varId` from census round `from` to round `to`. */
export function changeDoc(
  docs: Record<string, ValuesDoc>,
  varId: string,
  from: number,
  to: number,
): { doc: ValuesDoc; parts: (ChangeParts | null)[] } | null {
  const base =
    varId === CHANGE_PERSONS ? docs["pop.persons"] : docs["sex_ratio.females_per_1000_males"];
  const growth = docs["growth.pct"];
  if (!base || !growth || from >= to) return null;
  const n = base.byRound[String(base.rounds[0])].v.length;
  const v: (number | null)[] = [];
  const status: Record<string, string> = {};
  const notes: Record<string, string[]> = {};
  const flags: Record<string, string[]> = {};
  const classX: Record<string, string> = {};
  const year: Record<string, number> = {};
  const bases: Record<string, number | null> = {};
  const parts: (ChangeParts | null)[] = [];
  const interp: Record<string, { r0: number; r1: number; y0: number; y1: number }> = {};
  for (let i = 0; i < n; i++) {
    const k = String(i);
    const a: Observation = observation(base, from, i);
    const b: Observation = observation(base, to, i);
    year[k] = b.year;
    bases[k] = a.year;
    if (a.value === null || b.value === null || a.status !== "value" || b.status !== "value") {
      v.push(null);
      status[k] = a.status === "absent" || b.status === "absent" ? "absent" : "not-available";
      parts.push(null);
      continue;
    }
    if (!comparable(growth, i, from, to)) {
      v.push(null);
      status[k] = "not-applicable";
      notes[k] = [COMPARE_NOTE];
      parts.push(null);
      continue;
    }
    const years = b.year - a.year;
    v.push(
      varId === CHANGE_PERSONS
        ? (Math.pow(b.value / a.value, 1 / years) - 1) * 100
        : ((b.value - a.value) / years) * 10,
    );
    const both = [...new Set([...a.flags, ...b.flags])];
    if (both.length) flags[k] = both;
    const nts = [...new Set([...a.notes, ...b.notes])];
    if (nts.length) notes[k] = nts;
    // The weaker of the two classes: an estimate on either side makes the change an estimate.
    const classes = [a.valueClass, b.valueClass];
    const cls = classes.includes("source-estimated")
      ? "source-estimated"
      : classes.includes("adjusted")
        ? "adjusted"
        : "observed";
    if (cls !== "adjusted") classX[k] = cls;
    parts.push({
      from,
      to,
      yearFrom: a.year,
      yearTo: b.year,
      valueFrom: a.value,
      valueTo: b.value,
    });
    interp[k] = { r0: from, r1: to, y0: a.year, y1: b.year };
  }
  const doc: ValuesDoc = {
    var: varId,
    derived: true,
    method: varId === CHANGE_PERSONS ? "change.persons.v1" : "change.sex_ratio.v1",
    hasBase: true,
    basisRule: null,
    rounds: [to],
    byRound: {
      [String(to)]: {
        class: "adjusted",
        v,
        status,
        notes,
        flags,
        classX,
        year,
        base: bases,
        interp,
      },
    },
  };
  return { doc, parts };
}
