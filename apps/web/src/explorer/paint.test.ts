import { describe, expect, it } from "vitest";
import { palette } from "@/design/palette";
import { fakeDoc, fakeUnit } from "./fixtures";
import { dotsFor, factsOfBoth, paintDistricts } from "./paint";

const units = [
  fakeUnit(0, "country"),
  fakeUnit(1),
  fakeUnit(2),
  fakeUnit(3),
  fakeUnit(4),
  fakeUnit(5),
];

describe("paintDistricts (ADR-0013)", () => {
  const density = fakeDoc(
    "density.persons_per_km2",
    {
      2011: {
        v: [382, 10, 30, null, 600, 3000],
        status: { "3": "not-available" },
        classX: { "4": "source-estimated" },
      },
    },
    { derived: true },
  );
  const { paints, facts } = paintDistricts(density, 2011, units, "light");
  const ramp = palette.light.ramps.density;

  it("paints districts only, never the country or a state", () => {
    expect([...paints.keys()].sort()).toEqual([1, 2, 3, 4, 5]);
  });

  it("colours each figure by its class", () => {
    expect(paints.get(1)).toEqual({ colour: ramp[0], pattern: "none", classIndex: 0 });
    expect(paints.get(2)).toEqual({ colour: ramp[1], pattern: "none", classIndex: 1 });
    expect(paints.get(5)).toEqual({ colour: ramp[7], pattern: "none", classIndex: 7 });
  });

  it("hatches a district with no figure, and dots a census office estimate", () => {
    expect(paints.get(3)).toEqual({
      colour: palette.light.map.noFigure,
      pattern: "hatch",
      classIndex: null,
    });
    expect(paints.get(4)).toEqual({ colour: ramp[5], pattern: dotsFor(ramp[5]), classIndex: 5 });
  });

  it("counts districts per class for the legend, and says which keys it needs", () => {
    expect(facts.counts).toEqual([1, 1, 0, 0, 0, 1, 0, 1]);
    expect(facts).toMatchObject({ noFigure: true, offScale: false, estimate: true });
  });

  it("explains the patterns of both censuses side by side, with the later one's histogram", () => {
    const plain = { counts: [2, 3], noFigure: false, offScale: false, estimate: false };
    const earlier = { counts: [4, 1], noFigure: true, offScale: false, estimate: true };
    expect(factsOfBoth(earlier, plain)).toEqual({ ...earlier, counts: [2, 3] });
    expect(factsOfBoth(plain, plain)).toEqual(plain);
  });

  it("keeps growth over an interval far from ten years off the per-census scale", () => {
    const growth = fakeDoc(
      "growth.pct",
      { 1991: { v: [23.9, 33.1, 18.0, 4.2, 12.0, 25.0], base: { "1": 1971, "2": 1980 } } },
      { derived: true, hasBase: true },
    );
    const g = paintDistricts(growth, 1991, units, "light");
    // 1971–1991 is twenty years: no colour on a scale of ten-year changes.
    expect(g.paints.get(1)).toMatchObject({ pattern: "hatch", classIndex: null });
    // 1980–1991 is eleven years, which the census itself treats as a decade.
    expect(g.paints.get(2)?.classIndex).not.toBeNull();
    expect(g.facts).toMatchObject({ noFigure: true, offScale: true });
  });

  it("leaves districts neutral on the population layer, where circles carry the value", () => {
    const persons = fakeDoc("pop.persons", {
      2011: { v: [9000, 100, 200, 300, 400, 500], classX: { "2": "source-estimated" } },
    });
    const p = paintDistricts(persons, 2011, units, "dark");
    expect(p.paints.get(1)).toEqual({
      colour: palette.dark.map.unit,
      pattern: "none",
      classIndex: null,
    });
    expect(p.paints.get(2)?.pattern).toBe(dotsFor(palette.dark.map.unit));
    expect(p.facts.counts).toEqual([]);
  });
});

describe("dotsFor", () => {
  it("picks whichever dots stand out more against the fill", () => {
    const ramp = palette.light.ramps.density;
    expect(dotsFor(ramp[0])).toBe("dots-dark");
    expect(dotsFor(ramp[7])).toBe("dots-light");
  });
});
