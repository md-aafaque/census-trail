/**
 * Where a number comes from (F-05): its exact value, the formula with its inputs, and the
 * spreadsheet cells behind each input. Pure functions over the bundle, so they can be tested.
 */
import { kindOfFigure, METHOD_TEXT } from "./copy";
import {
  observation,
  type Locators,
  type Note,
  type Source,
  type Unit,
  type ValuesDoc,
} from "./data";
import { interpAt } from "./between";
import { formatNumber } from "./format";

export interface Cell {
  label: string;
  text: string;
  links: { label: string; href: string }[];
}

export interface ProvenanceModel {
  exact: string;
  formula: string | null;
  cells: Cell[];
  method: string | null;
  /** Where the methodology explains the method. */
  methodHref: string | null;
  kind: string;
  notes: Note[];
  retrieval: string;
}

export interface Bundle {
  units: Unit[];
  docs: Record<string, ValuesDoc | undefined>;
  notes: Record<string, Note>;
  sources: Record<string, Source>;
  locators: Locators | null;
}

const A02 = "census-in-a02";
const A01 = "census-in-a01";

function links(source: Source | undefined, fileKey: string, sourceId?: string) {
  const file = source?.files?.[fileKey];
  if (!file) return [];
  const out = [{ label: "Census website", href: file.officialUrl }];
  if (file.archiveUrl) out.push({ label: "Archived copy we used", href: file.archiveUrl });
  if (sourceId) out.push({ label: "Source page", href: `/sources#${sourceId}` });
  return out;
}

/** The methodology section that explains a method (F-05). */
export function methodHref(method: string | null): string | null {
  if (!method) return null;
  if (method.startsWith("density") || method === "interpolation.density.v1")
    return "/methodology#density";
  if (method.startsWith("interpolation")) return "/methodology#between";
  if (method.startsWith("sex_ratio")) return "/methodology#sex-ratio";
  if (method.startsWith("growth")) return "/methodology#growth";
  if (method.startsWith("change")) return "/methodology#compare";
  return "/methodology";
}

/** The A-2 cell holding a count for a unit in a round. */
export function countCell(
  b: Bundle,
  varId: string,
  unitIndex: number,
  round: number,
  label: string,
): Cell | null {
  const loc = b.locators?.[A02][String(unitIndex)];
  const row = loc?.rows[String(round)];
  const source = b.sources[A02];
  if (!loc || row === undefined || !source) return null;
  const file = source.files?.[loc.file];
  const column = source.columns?.[varId] ?? varId;
  return {
    label,
    text: `${source.census}, ${source.title}${file?.area ? `, ${file.area}` : ""}. Row ${row}, ${column}.`,
    links: links(source, loc.file, A02),
  };
}

function areaCell(b: Bundle, unit: Unit): Cell | null {
  const source = b.sources[A01];
  if (!source) return null;
  const key = Object.keys(source.files ?? {})[0];
  return {
    label: "Area",
    text: `${source.census}, ${source.title}. Row ${unit.areaRow}, column ${source.columns?.area ?? "Area"}.`,
    links: key ? links(source, key, A01) : [],
  };
}

/** The round whose actual census year is `year` for this unit (growth's base year). */
function roundOfYear(doc: ValuesDoc | undefined, unitIndex: number, year: number): number | null {
  if (!doc) return null;
  for (const r of doc.rounds) {
    if (observation(doc, r, unitIndex).year === year) return r;
  }
  return null;
}

function count(b: Bundle, varId: string, unitIndex: number, round: number): number | null {
  const doc = b.docs[varId];
  return doc ? observation(doc, round, unitIndex).value : null;
}

export function provenance(
  b: Bundle,
  varId: string,
  unitIndex: number,
  round: number,
): ProvenanceModel | null {
  const doc = b.docs[varId];
  const unit = b.units[unitIndex];
  if (!doc || !unit) return null;
  const obs = observation(doc, round, unitIndex);
  const notes = [...obs.notes, ...unit.notes]
    .map((id) => b.notes[id])
    .filter((n): n is Note => !!n);
  const model: ProvenanceModel = {
    exact:
      obs.value === null
        ? "No figure"
        : formatNumber(obs.value, Number.isInteger(obs.value) ? 0 : 2),
    formula: null,
    cells: [],
    method: obs.method ? (METHOD_TEXT[obs.method] ?? obs.method) : null,
    methodHref: methodHref(obs.method),
    kind: kindOfFigure(obs.valueClass, doc.derived),
    notes,
    retrieval:
      "The census files came from archived copies of the census website and are checksummed. " +
      "They will be re-checked against the census office's own site before launch.",
  };
  if (obs.value === null) return model;

  const add = (cell: Cell | null) => cell && model.cells.push(cell);

  // Compare (compare.ts): a change between two censuses, from the census figures at both ends.
  if (varId.startsWith("change.")) {
    const span = interpAt(doc, round, unitIndex).interp;
    if (!span) return model;
    const { r0, r1, y0, y1 } = span;
    const years = y1 - y0;
    if (varId === "change.persons_annual_pct") {
      const a = count(b, "pop.persons", unitIndex, r0);
      const z = count(b, "pop.persons", unitIndex, r1);
      if (a !== null && z !== null) {
        model.formula = `= ((${formatNumber(z, 0)} ÷ ${formatNumber(a, 0)})^(1/${years}) − 1) × 100`;
        model.cells.push({
          label: "Total change",
          text: `${formatNumber(((z - a) / a) * 100, 1)}% over ${years} years, ${z >= a ? "+" : "−"}${formatNumber(Math.abs(z - a), 0)} people`,
          links: [],
        });
      }
      add(countCell(b, "pop.persons", unitIndex, r0, `Persons, ${y0}`));
      add(countCell(b, "pop.persons", unitIndex, r1, `Persons, ${y1}`));
    } else {
      const s0 = count(b, "sex_ratio.females_per_1000_males", unitIndex, r0);
      const s1 = count(b, "sex_ratio.females_per_1000_males", unitIndex, r1);
      if (s0 !== null && s1 !== null) {
        model.formula = `= (${formatNumber(s1, 1)} − ${formatNumber(s0, 1)}) ÷ ${years} × 10`;
      }
      for (const r of [r0, r1]) {
        const y = r === r0 ? y0 : y1;
        add(countCell(b, "pop.females", unitIndex, r, `Females, ${y}`));
        add(countCell(b, "pop.males", unitIndex, r, `Males, ${y}`));
      }
    }
    return model;
  }

  // A year between censuses (between.ts): a census figure carried into it keeps its own source;
  // an interpolated value shows its formula and the census cells at both ends.
  const { interp, src } = interpAt(doc, round, unitIndex);
  if (src !== undefined && src !== round) return provenance(b, varId, unitIndex, src);
  if (interp) {
    const { r0, r1, y0, y1 } = interp;
    const at = (v: string, r: number) => count(b, v, unitIndex, r);
    const curve = (v: string) => {
      const p0 = at(v, r0);
      const p1 = at(v, r1);
      return p0 === null || p1 === null
        ? null
        : `${formatNumber(p0, 0)} × (${formatNumber(p1, 0)} ÷ ${formatNumber(p0, 0)})^(${round - y0}/${y1 - y0})`;
    };
    const ends = (v: string, label: string) => {
      add(countCell(b, v, unitIndex, r0, `${label}, ${y0}`));
      add(countCell(b, v, unitIndex, r1, `${label}, ${y1}`));
    };
    if (varId === "density.persons_per_km2") {
      const area = obs.basis === "rule" || obs.basis === null ? unit.areaKm2 : obs.basis;
      const persons = curve("pop.persons");
      if (persons) model.formula = `= ${persons} persons ÷ ${formatNumber(area, 2)} km²`;
      ends("pop.persons", "Persons");
    } else if (varId === "sex_ratio.females_per_1000_males") {
      const f = curve("pop.females");
      const m = curve("pop.males");
      if (f && m) model.formula = `= [${f}] females ÷ [${m}] males × ${formatNumber(1000, 0)}`;
      ends("pop.females", "Females");
      ends("pop.males", "Males");
    } else {
      const c = curve(varId);
      if (c) model.formula = `= ${c}`;
      ends(varId, "Count");
    }
    return model;
  }
  if (!doc.derived) {
    add(countCell(b, varId, unitIndex, round, "Count"));
    return model;
  }
  if (varId === "density.persons_per_km2") {
    const persons = count(b, "pop.persons", unitIndex, round);
    const area = obs.basis === "rule" ? unit.areaKm2 : obs.basis;
    if (persons !== null && area !== null) {
      model.formula = `= ${formatNumber(persons, 0)} persons ÷ ${formatNumber(area, 2)} km²`;
    }
    add(countCell(b, "pop.persons", unitIndex, round, "Persons"));
    if (obs.basis === "rule") add(areaCell(b, unit));
    else if (area !== null) {
      model.cells.push({
        label: "Area",
        text: `Only the area the census then covered: ${formatNumber(area, 2)} km² (see the note).`,
        links: [],
      });
    }
    // The census prints its own 2011 densities (Table A-1): show it, as a cross-check.
    if (round === 2011 && unit.densityPublished !== undefined) {
      const a01 = b.sources[A01];
      model.cells.push({
        label: "Cross-check",
        text: `The census itself prints ${formatNumber(unit.densityPublished, 0)} persons per km² for this ${unit.level === "country" ? "country" : unit.level} (${a01?.census ?? "Census of India 2011"}, ${a01?.title ?? "Table A-1"}, row ${unit.areaRow}).`,
        links: [],
      });
    }
  } else if (varId === "sex_ratio.females_per_1000_males") {
    const females = count(b, "pop.females", unitIndex, round);
    const males = count(b, "pop.males", unitIndex, round);
    if (females !== null && males !== null) {
      model.formula = `= ${formatNumber(females, 0)} females ÷ ${formatNumber(males, 0)} males × ${formatNumber(1000, 0)}`;
    }
    add(countCell(b, "pop.females", unitIndex, round, "Females"));
    add(countCell(b, "pop.males", unitIndex, round, "Males"));
  } else if (varId.startsWith("growth")) {
    const comparable = obs.method?.includes("comparable");
    const now = count(b, "pop.persons", unitIndex, round);
    const baseRound =
      obs.baseYear === null ? null : roundOfYear(b.docs["pop.persons"], unitIndex, obs.baseYear);
    const before = baseRound === null ? null : count(b, "pop.persons", unitIndex, baseRound);
    if (!comparable && now !== null && before !== null && obs.baseYear !== null) {
      model.formula =
        varId === "growth.pct"
          ? `= (${formatNumber(now, 0)} − ${formatNumber(before, 0)}) ÷ ${formatNumber(before, 0)} × 100`
          : `= ((${formatNumber(now, 0)} ÷ ${formatNumber(before, 0)})^(1/${obs.year - obs.baseYear}) − 1) × 100`;
    }
    add(countCell(b, "pop.persons", unitIndex, round, `Persons, ${obs.year}`));
    if (baseRound !== null)
      add(countCell(b, "pop.persons", unitIndex, baseRound, `Persons, ${obs.baseYear}`));
  }
  return model;
}
