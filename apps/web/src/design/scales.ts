/**
 * Classed colour scales for the map, one per variable. Breaks are fixed across all census years,
 * so a colour means the same value in every year. Each class includes its lower break and excludes
 * its upper one: with breaks [25, 50], the value 25 is in "25 to 50", not "under 25".
 *
 * Breaks were chosen from the distribution of district values in india-population@0.1.0
 * (all 12 census rounds); the evidence is in the private design-system notes.
 */
import { palette, type Theme } from "./palette";

export type ScaleKind = "sequential" | "diverging";

export interface ClassedScale {
  /** Variable ID from the dataset (`var_id`). */
  varId: string;
  kind: ScaleKind;
  /** Ascending break values. There is one more class than there are breaks. */
  breaks: readonly number[];
  /** Diverging scales only: the value that separates the two arms. Always one of the breaks. */
  midpoint?: number;
  /** Fill colour for each class, lowest class first. */
  colours: (theme: Theme) => readonly string[];
}

/** Index of the class that contains `value`. */
export function classify(value: number, breaks: readonly number[]): number {
  if (!Number.isFinite(value)) throw new Error(`Cannot classify ${value}`);
  let k = 0;
  while (k < breaks.length && value >= breaks[k]) k += 1;
  return k;
}

const density: ClassedScale = {
  varId: "density.persons_per_km2",
  kind: "sequential",
  breaks: [25, 50, 100, 250, 500, 1000, 2500],
  colours: (theme) => palette[theme].ramps.density,
};

/**
 * Growth: three classes of decline and five of increase. Equal distance from zero gets equal
 * lightness, so a 10–20% decline is as strong as a 10–20% increase. The steepest decline class
 * (below −20%) shares the third step with 20–30% growth; declines that large are rare.
 */
function growthColours(theme: Theme): readonly string[] {
  const { growthDecline: d, growthIncrease: i } = palette[theme].ramps;
  return [d[2], d[1], d[0], i[0], i[1], i[2], i[3], i[4]];
}

const growthPerCensusInterval: ClassedScale = {
  varId: "growth.pct",
  kind: "diverging",
  breaks: [-20, -10, 0, 10, 20, 30, 50],
  midpoint: 0,
  colours: growthColours,
};

/** Annual breaks sit close to the per-decade ones: 1% a year is about 10.5% over ten years. */
const growthAnnual: ClassedScale = {
  varId: "growth.annual_pct",
  kind: "diverging",
  breaks: [-2, -1, 0, 1, 2, 3, 5],
  midpoint: 0,
  colours: growthColours,
};

/** Sex ratio: five classes below parity (1,000 females per 1,000 males) and three above. */
const sexRatio: ClassedScale = {
  varId: "sex_ratio.females_per_1000_males",
  kind: "diverging",
  breaks: [800, 850, 900, 950, 1000, 1050, 1100],
  midpoint: 1000,
  colours: (theme) => {
    const { sexRatioBelowParity: b, sexRatioAboveParity: a } = palette[theme].ramps;
    return [b[4], b[3], b[2], b[1], b[0], a[0], a[1], a[2]];
  },
};

/** Compare (F-03): change per year between any two censuses, on the growth-per-year scale. */
const changePersons: ClassedScale = { ...growthAnnual, varId: "change.persons_annual_pct" };

/**
 * Compare: change in the sex ratio per ten years. Over 1901–2011, 90% of districts fall between
 * −13 and +9 per decade; over 2001–2011, between −23 and +41 (measured 2026-12-11).
 */
const changeSexRatio: ClassedScale = {
  varId: "change.sex_ratio_per_decade",
  kind: "diverging",
  breaks: [-20, -10, 0, 10, 20, 30, 50],
  midpoint: 0,
  colours: growthColours,
};

export const scales: Readonly<Record<string, ClassedScale>> = Object.fromEntries(
  [density, growthPerCensusInterval, growthAnnual, sexRatio, changePersons, changeSexRatio].map(
    (s) => [s.varId, s],
  ),
);

/**
 * Growth over an interval that is not about ten years cannot sit on the per-decade scale. Such
 * units get no colour on that scale (the annual scale still colours them). Intervals of 9–11
 * years count as a decade: the census itself compares the off-round Goa and Puducherry counts
 * with the national rounds.
 */
export function onDecadeScale(year: number, baseYear: number): boolean {
  return Math.abs(year - baseYear - 10) <= 1;
}

/**
 * Population counts are drawn as circles whose area is proportional to the count. There is no
 * minimum size: a very small district gets a very small circle, and the tooltip and table carry
 * the exact figure.
 */
export function circleRadiusPx(
  persons: number,
  maxRadiusPx: number,
  referencePersons = 10_000_000,
): number {
  if (!(persons >= 0)) throw new Error(`Cannot size a circle for ${persons}`);
  return maxRadiusPx * Math.sqrt(persons / referencePersons);
}
