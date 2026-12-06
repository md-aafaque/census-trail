/**
 * Colour tokens for both themes. This file is the source of truth: `src/app/tokens.css` repeats
 * the same values as CSS custom properties, and `design.test.ts` fails if the two differ or if any
 * colour check below stops passing.
 *
 * Data ramps were designed in OKLCH and checked with simulated colour-vision deficiency
 * (Machado et al. 2009). The dark theme has its own steps from the same hue families: low values
 * recede into the dark surface and high values come forward.
 */

export const THEMES = ["light", "dark"] as const;
export type Theme = (typeof THEMES)[number];

export interface UiColours {
  /** Page background behind content pages. */
  paper: string;
  /** Cards, panels, popovers and the legend. */
  surface: string;
  /** Hover and selected rows, input wells. */
  sunken: string;
  /** Hairline dividers. Decorative only: never the sole boundary of a control. */
  line: string;
  /** Control borders and other non-text UI that needs 3:1 against its surroundings. */
  lineStrong: string;
  /** Primary text. */
  ink: string;
  /** Secondary text: labels, units, captions. */
  ink2: string;
  /** Tertiary text and icons: metadata, attribution. Still meets 4.5:1 on every surface. */
  ink3: string;
}

export interface MapBaseColours {
  /** Sea and inland water. */
  water: string;
  /** Land outside the units being mapped (neighbouring countries). */
  land: string;
  /** Mapped units with no figure for the selected census, drawn under the no-figure hatch. */
  noFigure: string;
  /** Lines of the no-figure hatch. */
  hatch: string;
  /** Fill of mapped units when the layer draws symbols instead of colouring the units. */
  unit: string;
  /** Proportional symbols (population circles), drawn at 72% opacity with a surface-coloured ring. */
  symbol: string;
}

/** Diverging arms are listed from the midpoint outwards: index 0 sits next to the midpoint. */
export interface DataRamps {
  /** Sequential, 8 classes, lowest value first. */
  density: readonly string[];
  growthDecline: readonly string[];
  growthIncrease: readonly string[];
  sexRatioBelowParity: readonly string[];
  sexRatioAboveParity: readonly string[];
}

export interface Palette {
  ui: UiColours;
  map: MapBaseColours;
  ramps: DataRamps;
}

export const palette: Record<Theme, Palette> = {
  light: {
    ui: {
      paper: "#fbfaf8",
      surface: "#ffffff",
      sunken: "#f3f2ef",
      line: "#e0dfdd",
      lineStrong: "#8d8c89",
      ink: "#1f1e1b",
      ink2: "#565553",
      ink3: "#6e6d6b",
    },
    map: {
      water: "#c6d9e4",
      land: "#e4e4e2",
      noFigure: "#cfcfcf",
      hatch: "#717171",
      unit: "#f7f7f4",
      symbol: "#2c3774",
    },
    ramps: {
      density: [
        "#fff9c7",
        "#cae393",
        "#8cc989",
        "#34ae95",
        "#00879e",
        "#1d5e95",
        "#2c3774",
        "#29124b",
      ],
      growthDecline: ["#fee2ff", "#e0b8ee", "#b793d4", "#8d71ba", "#64509f"],
      growthIncrease: ["#ebf4b6", "#b9d591", "#84b472", "#4b9459", "#007349"],
      sexRatioBelowParity: ["#ffebc1", "#e9c28b", "#d0985d", "#b66e31", "#9a4300"],
      sexRatioAboveParity: ["#cbf5ff", "#93d6e3", "#5cb3c3", "#0f92a3", "#006d79"],
    },
  },
  dark: {
    ui: {
      paper: "#100f0d",
      surface: "#1a1917",
      sunken: "#232321",
      line: "#32312f",
      lineStrong: "#6f6f6c",
      ink: "#f1f0ed",
      ink2: "#b5b4b1",
      ink3: "#999895",
    },
    map: {
      water: "#070f16",
      land: "#1f1e1c",
      noFigure: "#353535",
      hatch: "#838383",
      unit: "#2c2b29",
      symbol: "#8aa2e4",
    },
    ramps: {
      density: [
        "#3b2261",
        "#443f83",
        "#495fa1",
        "#2788b0",
        "#43ac9d",
        "#91c390",
        "#c4dba5",
        "#f1f3c4",
      ],
      growthDecline: ["#47325a", "#654983", "#8463ad", "#a480d9", "#c3a1ff"],
      growthIncrease: ["#2d451d", "#3f642a", "#56853d", "#6ea752", "#87cb6a"],
      sexRatioBelowParity: ["#54350d", "#774f0c", "#9a6c18", "#bc8c27", "#dfae39"],
      sexRatioAboveParity: ["#004551", "#006471", "#008692", "#00a9b4", "#00cfd5"],
    },
  },
};
