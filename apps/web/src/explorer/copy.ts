/**
 * Interface wording. Census terms are used as published; the kind-of-figure labels follow the
 * design system ("Numbers and copy"). Nothing here is a number: numbers come from the bundle.
 */

export type LayerId = "population" | "density" | "growth" | "sexratio";
export type GrowthMeasure = "interval" | "annual";

export const LAYERS: LayerId[] = ["population", "density", "growth", "sexratio"];
/** The layer the explorer opens on (ADR-0013). */
export const DEFAULT_LAYER: LayerId = "density";

export const LAYER_TAB: Record<LayerId, string> = {
  population: "Population",
  density: "Density",
  growth: "Growth",
  sexratio: "Sex ratio",
};

export function layerVar(layer: LayerId, measure: GrowthMeasure): string {
  switch (layer) {
    case "population":
      return "pop.persons";
    case "density":
      return "density.persons_per_km2";
    case "growth":
      return measure === "annual" ? "growth.annual_pct" : "growth.pct";
    case "sexratio":
      return "sex_ratio.females_per_1000_males";
  }
}

export const VAR_TITLE: Record<string, string> = {
  "pop.persons": "Population",
  "pop.males": "Males",
  "pop.females": "Females",
  "density.persons_per_km2": "Population density",
  "growth.pct": "Population growth",
  "growth.annual_pct": "Population growth",
  "sex_ratio.females_per_1000_males": "Sex ratio",
  "change.persons_annual_pct": "Population change",
  "change.sex_ratio_per_decade": "Change in sex ratio",
};

/** The unit line under the legend title. */
export const VAR_LEGEND_UNIT: Record<string, string> = {
  "pop.persons": "Circle area shows the number of people in each district",
  "density.persons_per_km2": "Persons per km² of census area",
  "growth.pct": "Change since the previous census (%)",
  "growth.annual_pct": "Average change per year (%)",
  "sex_ratio.females_per_1000_males": "Females per 1,000 males",
  "change.persons_annual_pct": "Average change per year between the two censuses (%)",
  "change.sex_ratio_per_decade": "Change in females per 1,000 males, per ten years",
};

/** Short unit shown after a value. */
export const VAR_UNIT: Record<string, string> = {
  "pop.persons": "people",
  "pop.males": "males",
  "pop.females": "females",
  "density.persons_per_km2": "persons per km²",
  "growth.pct": "",
  "growth.annual_pct": "a year",
  "sex_ratio.females_per_1000_males": "females per 1,000 males",
  "change.persons_annual_pct": "a year",
  "change.sex_ratio_per_decade": "per 10 years",
};

const CLASS_LABEL: Record<string, string> = {
  observed: "Census count",
  adjusted: "Census figure on 2011 boundaries",
  "source-estimated": "Census office estimate",
  interpolated: "Interpolated by this site",
};

const DERIVED_LABEL: Record<string, string> = {
  observed: "From census counts",
  adjusted: "From census figures on 2011 boundaries",
  "source-estimated": "From census office estimates",
  interpolated: "Interpolated by this site",
};

export function kindOfFigure(valueClass: string | null, derived: boolean): string {
  if (!valueClass) return "No figure";
  return (derived ? DERIVED_LABEL : CLASS_LABEL)[valueClass] ?? valueClass;
}

/** The legend footer: which kind of figure the whole map shows. */
export function legendClassLine(round: number, between = false): string {
  if (between)
    return `Values for ${round} interpolated by this site between each district's censuses`;
  return round === 2011
    ? "Census 2011 counts"
    : `Census ${round} figures, re-expressed on 2011 districts by the census office`;
}

export const FLAG_TEXT: Record<string, string> = {
  "partial-coverage": "Covers only the part of this area that the census enumerated then.",
  "coverage-uncertain": "Which areas this total covers is uncertain; see the note.",
  "coverage-change":
    "The area covered changed between the two censuses, so the census's own comparable growth is shown.",
  "not-comparable": "Not comparable with later years; see the note.",
  "includes-source-estimates": "Includes census office estimates for some of its parts.",
  "interpolated-gap": "Interpolated across a census that was not held here.",
  "estimate-endpoint": "Interpolated from a census office estimate.",
  step: "A growth figure covers a whole census interval; this is the interval containing the year.",
};

export const METHOD_TEXT: Record<string, string> = {
  "density.v1": "Persons divided by the census area.",
  "sex_ratio.v1": "Females per 1,000 males.",
  "growth.pct.v1": "Change since the previous census, as a share of the earlier count.",
  "growth.annual.v1": "Average yearly change (compound) between the two censuses.",
  "growth.comparable.v1":
    "The census's own comparable growth figure, because the area covered changed.",
  "growth.annual.comparable.v1":
    "Average yearly change worked out from the census's comparable growth figure.",
  "change.persons.v1":
    "Average change per year (compound) between the two censuses, worked out by this site from the census counts.",
  "change.sex_ratio.v1":
    "The difference between the two censuses' sex ratios, per ten years, worked out by this site.",
  "interpolation.geometric.v1":
    "Interpolated by this site: a constant rate of growth between the two censuses. Not a census figure.",
  "interpolation.density.v1":
    "Interpolated persons divided by the census area. Not a census figure.",
  "interpolation.sex_ratio.v1":
    "Interpolated females per 1,000 interpolated males. Not a census figure.",
};

/**
 * The areas India claims that the census did not count (F-06, modern mode), by claim ID. Each
 * statement rests on the boundary data: the area's overlap with Alhasan's Pakistan
 * administrative layer and Natural Earth's Shaksgam Valley ("Admin. by China; Ceded to China by
 * Pakistan; Claimed by India"), and LSIB's disputed-area polygons.
 */
export const CLAIM_TEXT: Record<string, { title: string; text: string }> = {
  "datameet.data-not-available": {
    title: "Claimed by India, not counted by the census",
    text: "Most of this area is administered by Pakistan (Azad Kashmir and Gilgit-Baltistan). It also takes in the Shaksgam Valley, administered by China and claimed by India, and part of the Siachen–Saltoro area.",
  },
  "lsib.aksai-chin-in-leh": {
    title: "Aksai Chin: claimed by India, not counted by the census",
    text: "The disputed area in the US State Department's boundary data (LSIB), and the parts of Leh district's outline beyond it. The census counted only the rest of the district.",
  },
};

/** How borders are drawn (ADR-0004), for the legend, by worldview. */
export const BORDER_LINE: Record<"official" | "control", string> = {
  official:
    "Borders: today's, as India officially shows them. Hatched: areas India claims that the census did not count; dashed: the limit of census enumeration, along the Line of Control and Line of Actual Control.",
  control:
    "Borders: the Line of Control and Line of Actual Control drawn as the border in practice; dashed: India's claimed border. Hatched areas were not counted by the census.",
};

export const BORDER_SOURCES =
  "Lines: DataMeet (CC BY 2.5 IN), LSIB (US State Department) and, along Sir Creek, the Survey of India; Line of Control identified with Natural Earth; approximate.";

/** The same reasons, short enough for a table cell. */
export const NO_FIGURE_SHORT: Record<string, string> = {
  "not-available": "No census figure",
  "not-applicable": "Not comparable",
  absent: "No figure",
};

export const NO_FIGURE_TEXT: Record<string, string> = {
  "not-available": "No census figure for this place in this year.",
  "not-applicable": "No figure: it would not be comparable. See the note.",
  absent: "No figure: the census has none for this place in this year or the census before.",
};
