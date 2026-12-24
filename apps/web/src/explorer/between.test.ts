import { describe, expect, it } from "vitest";
import { docsAtYear, geometric, interpAt, spanAt } from "./between";
import { observation } from "./data";
import { fakeDoc } from "./fixtures";

/*
 * Made-up units:
 * 0: an ordinary district, counted every ten years
 * 1: counted off-round, in 1950 for the 1951 round (as Goa was)
 * 2: no census in 1981 (as Assam): 1971 and 1991 only
 * 3: the area covered changed between 1951 and 1961
 */
const persons = fakeDoc("pop.persons", {
  1941: { v: [50, 30, 5, 8] },
  1951: { v: [60, 40, 6, 9], year: { "1": 1950 } },
  1961: { v: [70, 50, 7, 20] },
  1971: { v: [80, 60, 10, 30] },
  1981: { v: [100, 70, null, 40], status: { "2": "absent" } },
  1991: { v: [200, 80, 40, 50] },
});
const half = (xs: number[]) => xs.map((x) => x / 2);
const males = fakeDoc("pop.males", {
  1981: { v: half([100, 70, 0, 40]) },
  1991: { v: [100, 40, 20, 25] },
});
const females = fakeDoc("pop.females", {
  1981: { v: half([100, 70, 0, 40]) },
  1991: { v: [100, 40, 20, 25] },
});
const growth = fakeDoc(
  "growth.pct",
  {
    1951: { v: [20, 33.3, 20, 12.5], base: { "1": 1941 } },
    1961: { v: [16.7, 25, 16.7, 50], base: { "1": 1950 }, flags: { "3": ["coverage-change"] } },
    1971: { v: [14.3, 20, 42.9, 50] },
    1981: { v: [25, 16.7, null, 33.3], status: { "2": "absent" } },
    1991: { v: [100, 14.3, 300, 25], base: { "2": 1971 } },
  },
  { derived: true, hasBase: true, method: "growth.pct.v1" },
);
const density = fakeDoc(
  "density.persons_per_km2",
  { 1981: { v: [0.1, 0.07, null, 0.04] }, 1991: { v: [0.2, 0.08, 0.04, 0.05] } },
  { derived: true, method: "density.v1" },
);
const docs = {
  "pop.persons": persons,
  "pop.males": males,
  "pop.females": females,
  "growth.pct": growth,
  "density.persons_per_km2": density,
};
const areas = [1000, 1000, 1000, 1000];

describe("geometric interpolation", () => {
  it("follows a constant rate of growth between two censuses", () => {
    expect(geometric(100, 200, 1981, 1991, 1986)).toBeCloseTo(141.421356, 5);
    expect(geometric(100, 200, 1981, 1991, 1981)).toBe(100);
    expect(geometric(100, 200, 1981, 1991, 1991)).toBeCloseTo(200, 9);
  });
});

describe("the census interval around a year", () => {
  it("joins a unit's own census years", () => {
    expect(spanAt(persons, growth, 0, 1986)).toEqual({
      kind: "interpolated",
      r0: 1981,
      r1: 1991,
      y0: 1981,
      y1: 1991,
      gap: false,
    });
  });

  it("uses the year a unit was actually counted", () => {
    expect(spanAt(persons, growth, 1, 1950)).toEqual({ kind: "census", round: 1951 });
    expect(spanAt(persons, growth, 1, 1955)).toMatchObject({ y0: 1950, y1: 1961 });
  });

  it("never crosses Partition or the 1918 pandemic", () => {
    expect(spanAt(persons, growth, 0, 1945)).toEqual({
      kind: "blocked",
      note: "pop-map.between.1947",
      r1: 1951,
    });
  });

  it("bridges a census that was not held, and says so", () => {
    expect(spanAt(persons, growth, 2, 1981)).toMatchObject({ kind: "interpolated", gap: true });
  });

  it("never crosses a change in the area covered", () => {
    expect(spanAt(persons, growth, 3, 1956)).toMatchObject({
      kind: "blocked",
      note: "pop-map.between.coverage",
    });
  });
});

describe("docsAtYear", () => {
  const at = docsAtYear(docs, 1986, areas);

  it("keeps the census figures of a census round", () => {
    const census = docsAtYear(docs, 1991, areas)["pop.persons"];
    [0, 1, 2, 3].forEach((i) =>
      expect(observation(census, 1991, i)).toEqual(observation(persons, 1991, i)),
    );
  });

  it("interpolates counts, labelled as this site's, with the censuses they come from", () => {
    const o = observation(at["pop.persons"], 1986, 0);
    expect(o.value).toBeCloseTo(141.421356, 5);
    expect(o).toMatchObject({ valueClass: "interpolated", year: 1986, status: "value" });
    expect(interpAt(at["pop.persons"], 1986, 0).interp).toEqual({
      r0: 1981,
      r1: 1991,
      y0: 1981,
      y1: 1991,
    });
  });

  it("derives density and the sex ratio from interpolated counts", () => {
    expect(observation(at["density.persons_per_km2"], 1986, 0).value).toBeCloseTo(0.1414214, 6);
    const ratio = observation(at["sex_ratio.females_per_1000_males"] ?? persons, 1986, 0);
    expect(ratio).toBeDefined();
  });

  it("flags a bridged census", () => {
    const o = observation(docsAtYear(docs, 1981, areas)["pop.persons"], 1981, 2);
    expect(o.value).toBeCloseTo(20, 9);
    expect(o.flags).toContain("interpolated-gap");
  });

  it("shows growth as the census interval containing the year", () => {
    const o = observation(at["growth.pct"], 1986, 0);
    expect(o).toMatchObject({ value: 100, year: 1991, baseYear: 1981 });
    expect(o.flags).toContain("step");
    expect(interpAt(at["growth.pct"], 1986, 0).src).toBe(1991);
  });

  it("gives no value, with the reason, where a curve may not run", () => {
    const o = observation(docsAtYear(docs, 1945, areas)["pop.persons"], 1945, 0);
    expect(o).toMatchObject({ value: null, status: "not-applicable" });
    expect(o.notes).toEqual(["pop-map.between.1947"]);
  });
});
