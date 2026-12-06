import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { contrastRatio, deltaE, oklch, type Deficiency } from "./colour";
import { palette, THEMES, type Palette, type Theme } from "./palette";
import { circleRadiusPx, classify, onDecadeScale, scales } from "./scales";

/**
 * Thresholds. Delta E is Euclidean distance in OKLab x100.
 * - Neighbouring classes must differ by at least 8 for normal, protan and deutan vision.
 * - Tritan vision (about 1 in 10,000 people) is held to a lower floor: the palest growth steps on
 *   either side of zero measure 3.2. The table view and tooltips carry exact values for everyone.
 */
const MIN_DELTA_E = 8;
const MIN_DELTA_E_TRITAN = 3;
const MIN_DELTA_L = 0.06;
const VISIONS: (Deficiency | undefined)[] = [undefined, "protan", "deutan"];

function worstDeltaE(pairs: [string, string][], visions = VISIONS): number {
  return Math.min(...pairs.flatMap(([a, b]) => visions.map((v) => deltaE(a, b, v))));
}

function neighbours(colours: readonly string[]): [string, string][] {
  return colours.slice(1).map((c, i) => [colours[i], c]);
}

function lightness(colours: readonly string[]): number[] {
  return colours.map((c) => oklch(c).l);
}

/** Lightness moves away from the surface as values move away from the low end (or midpoint). */
function expectRampLightness(colours: readonly string[], theme: Theme) {
  const ls = lightness(colours);
  for (let i = 1; i < ls.length; i += 1) {
    const step = theme === "light" ? ls[i - 1] - ls[i] : ls[i] - ls[i - 1];
    expect(step, `${colours[i - 1]} → ${colours[i]}`).toBeGreaterThanOrEqual(MIN_DELTA_L);
  }
}

describe.each(THEMES)("%s theme", (theme) => {
  const p: Palette = palette[theme];

  it("density ramp: monotone lightness and distinct neighbours under colour-vision deficiency", () => {
    expect(p.ramps.density).toHaveLength(8);
    expectRampLightness(p.ramps.density, theme);
    expect(worstDeltaE(neighbours(p.ramps.density))).toBeGreaterThanOrEqual(MIN_DELTA_E);
    expect(worstDeltaE(neighbours(p.ramps.density), ["tritan"])).toBeGreaterThanOrEqual(6);
  });

  it.each([
    ["growth", p.ramps.growthDecline, p.ramps.growthIncrease],
    ["sex ratio", p.ramps.sexRatioBelowParity, p.ramps.sexRatioAboveParity],
  ] as const)("%s arms: monotone, distinct within and across the midpoint", (_, low, high) => {
    for (const arm of [low, high]) {
      expect(arm).toHaveLength(5);
      expectRampLightness(arm, theme);
    }
    const pairs: [string, string][] = [
      ...neighbours(low),
      ...neighbours(high),
      ...low.map((c, i): [string, string] => [c, high[i]]),
    ];
    expect(worstDeltaE(pairs)).toBeGreaterThanOrEqual(MIN_DELTA_E);
    expect(worstDeltaE(pairs, ["tritan"])).toBeGreaterThanOrEqual(MIN_DELTA_E_TRITAN);
  });

  it.each(Object.values(scales))(
    "scale $varId: one colour per class, neighbours distinct",
    (scale) => {
      const colours = scale.colours(theme);
      expect(colours).toHaveLength(scale.breaks.length + 1);
      expect([...scale.breaks].sort((a, b) => a - b)).toEqual(scale.breaks);
      expect(worstDeltaE(neighbours(colours))).toBeGreaterThanOrEqual(MIN_DELTA_E);
      if (scale.kind === "diverging") expect(scale.breaks).toContain(scale.midpoint);
    },
  );

  it("lowest density class stands apart from neighbouring land", () => {
    expect(worstDeltaE([[p.ramps.density[0], p.map.land]])).toBeGreaterThanOrEqual(7.5);
  });

  it("text meets WCAG AA (4.5:1) and control borders 3:1 on every surface", () => {
    for (const bg of [p.ui.surface, p.ui.paper, p.ui.sunken]) {
      for (const text of [p.ui.ink, p.ui.ink2, p.ui.ink3]) {
        expect(contrastRatio(text, bg), `${text} on ${bg}`).toBeGreaterThanOrEqual(4.5);
      }
      expect(contrastRatio(p.ui.lineStrong, bg), `border on ${bg}`).toBeGreaterThanOrEqual(3);
    }
  });

  it("no-figure hatch is visible (3:1 against its own fill)", () => {
    expect(contrastRatio(p.map.hatch, p.map.noFigure)).toBeGreaterThanOrEqual(3);
  });

  it("population circles stand out from the units under them, with margin for 72% opacity", () => {
    expect(contrastRatio(p.map.symbol, p.map.unit)).toBeGreaterThanOrEqual(4.5);
    expect(deltaE(p.map.unit, p.map.land)).toBeGreaterThanOrEqual(5);
  });
});

describe("tokens.css repeats palette.ts exactly", () => {
  const css = readFileSync(new URL("../app/tokens.css", import.meta.url), "utf8");

  function block(start: string): Record<string, string> {
    const at = css.indexOf(start);
    expect(at, `block "${start}"`).toBeGreaterThanOrEqual(0);
    const body = css.slice(at, css.indexOf("\n}", at));
    return Object.fromEntries(
      [...body.matchAll(/--([a-z0-9-]+):\s*(#[0-9a-f]{6});/g)].map((m) => [m[1], m[2]]),
    );
  }

  function expected(theme: Theme): Record<string, string> {
    const { ui, map, ramps } = palette[theme];
    const arm = (name: string, colours: readonly string[]) =>
      Object.fromEntries(colours.map((c, i) => [`${name}-${i + 1}`, c]));
    return {
      paper: ui.paper,
      surface: ui.surface,
      sunken: ui.sunken,
      line: ui.line,
      "line-strong": ui.lineStrong,
      ink: ui.ink,
      "ink-2": ui.ink2,
      "ink-3": ui.ink3,
      "map-water": map.water,
      "map-land": map.land,
      "map-no-figure": map.noFigure,
      "map-hatch": map.hatch,
      "map-unit": map.unit,
      "map-symbol": map.symbol,
      ...Object.fromEntries(ramps.density.map((c, i) => [`density-${i}`, c])),
      ...arm("growth-decline", ramps.growthDecline),
      ...arm("growth-increase", ramps.growthIncrease),
      ...arm("sex-ratio-below", ramps.sexRatioBelowParity),
      ...arm("sex-ratio-above", ramps.sexRatioAboveParity),
    };
  }

  it("light values", () => expect(block(":root {")).toEqual(expected("light")));
  it("dark values for the OS preference", () =>
    expect(block(':root:where(:not([data-theme="light"])) {')).toEqual(expected("dark")));
  it("dark values for the viewer's choice", () =>
    expect(block(':root[data-theme="dark"] {')).toEqual(expected("dark")));
});

describe("classify", () => {
  const breaks = [25, 50, 100];
  it("puts a value on a break into the class above it", () => {
    expect(classify(24.999, breaks)).toBe(0);
    expect(classify(25, breaks)).toBe(1);
    expect(classify(99.9, breaks)).toBe(2);
    expect(classify(100, breaks)).toBe(3);
    expect(classify(36155.2, breaks)).toBe(3);
  });
  it("handles negative values on diverging scales", () => {
    const growth = scales["growth.pct"].breaks;
    expect(classify(-58.5, growth)).toBe(0);
    expect(classify(-0.3, growth)).toBe(2);
    expect(classify(0, growth)).toBe(3);
  });
  it("refuses non-numbers", () => {
    expect(() => classify(Number.NaN, breaks)).toThrow();
  });
});

describe("onDecadeScale", () => {
  it.each([
    [2011, 2001, true],
    [1921, 1910, true],
    [1971, 1962, true],
    [1991, 1971, false],
    [1948, 1941, false],
    [1961, 1948, false],
    [1962, 1950, false],
  ])("%i over %i → %s", (year, base, expected) => expect(onDecadeScale(year, base)).toBe(expected));
});

describe("circleRadiusPx", () => {
  it("makes circle area proportional to the count", () => {
    const r1 = circleRadiusPx(1_000_000, 30);
    const r4 = circleRadiusPx(4_000_000, 30);
    expect(r4 / r1).toBeCloseTo(2, 10);
    expect(circleRadiusPx(10_000_000, 30)).toBeCloseTo(30, 10);
    expect(circleRadiusPx(0, 30)).toBe(0);
  });
});
