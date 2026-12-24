/**
 * What each district looks like on the map for one variable, round and theme: its fill colour
 * and its pattern (ADR-0013). Kept free of map code so it can be tested on its own.
 */
import { contrastRatio } from "@/design/colour";
import { palette, type Theme } from "@/design/palette";
import { classify, onDecadeScale, scales } from "@/design/scales";
import { observation, type Observation, type Unit, type ValuesDoc } from "./data";

export type Pattern = "none" | "hatch" | "dots-dark" | "dots-light";

export interface UnitPaint {
  colour: string;
  pattern: Pattern;
  /** Class index on the scale, or null when there is no figure to colour. */
  classIndex: number | null;
}

export interface PaintFacts {
  /** Districts per class, for the legend's histogram. */
  counts: number[];
  noFigure: boolean;
  offScale: boolean;
  estimate: boolean;
}

/** Side by side, the legend must explain what either half shows. The histogram is the later year's. */
export function factsOfBoth(earlier: PaintFacts, later: PaintFacts): PaintFacts {
  return {
    counts: later.counts,
    noFigure: earlier.noFigure || later.noFigure,
    offScale: earlier.offScale || later.offScale,
    estimate: earlier.estimate || later.estimate,
  };
}

const DARK_INK = "#1f1e1b";

/** Dots are dark or light, whichever stands out more against the fill. */
export function dotsFor(fill: string): Pattern {
  return contrastRatio(DARK_INK, fill) >= contrastRatio("#ffffff", fill)
    ? "dots-dark"
    : "dots-light";
}

/** True when the observation has a figure that belongs on this variable's colour scale. */
export function onScale(varId: string, obs: Observation): boolean {
  if (obs.status !== "value" || obs.value === null) return false;
  if (varId === "growth.pct" && obs.baseYear !== null) return onDecadeScale(obs.year, obs.baseYear);
  return true;
}

export function paintDistricts(
  doc: ValuesDoc,
  round: number,
  units: Unit[],
  theme: Theme,
): { paints: Map<number, UnitPaint>; facts: PaintFacts } {
  const { map } = palette[theme];
  const scale = scales[doc.var];
  const colours = scale?.colours(theme);
  const paints = new Map<number, UnitPaint>();
  const facts: PaintFacts = {
    counts: new Array<number>(colours?.length ?? 0).fill(0),
    noFigure: false,
    offScale: false,
    estimate: false,
  };
  units.forEach((unit, index) => {
    if (unit.level !== "district") return;
    const obs = observation(doc, round, index);
    if (!onScale(doc.var, obs)) {
      facts.noFigure = true;
      if (obs.status === "value") facts.offScale = true;
      paints.set(index, { colour: map.noFigure, pattern: "hatch", classIndex: null });
      return;
    }
    const estimated =
      obs.valueClass === "source-estimated" || obs.flags.includes("estimate-endpoint");
    if (estimated) facts.estimate = true;
    if (!scale || !colours) {
      // Symbols layer (population): districts stay neutral; circles carry the value.
      paints.set(index, {
        colour: map.unit,
        pattern: estimated ? dotsFor(map.unit) : "none",
        classIndex: null,
      });
      return;
    }
    const k = classify(obs.value as number, scale.breaks);
    facts.counts[k] += 1;
    paints.set(index, {
      colour: colours[k],
      pattern: estimated ? dotsFor(colours[k]) : "none",
      classIndex: k,
    });
  });
  return { paints, facts };
}
