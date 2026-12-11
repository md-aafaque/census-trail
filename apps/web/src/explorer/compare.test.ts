import { describe, expect, it } from "vitest";
import { CHANGE_PERSONS, CHANGE_SEX_RATIO, changeDoc, changeVar, COMPARE_NOTE } from "./compare";
import { observation } from "./data";
import { fakeDoc } from "./fixtures";

// Made-up units: 0 ordinary; 1 the area covered changed in 1961; 2 no figure in 1951.
const persons = fakeDoc("pop.persons", {
  1951: { v: [100, 100, null], status: { "2": "not-available" }, class: "adjusted" },
  1961: { v: [150, 300, 10], class: "adjusted" },
  1971: { v: [400, 400, 20], class: "observed" },
});
const growth = fakeDoc(
  "growth.pct",
  {
    1961: { v: [50, 200, null], flags: { "1": ["coverage-change"] }, status: { "2": "absent" } },
    1971: { v: [166.7, 33.3, 100] },
  },
  { derived: true, hasBase: true },
);
const ratio = fakeDoc("sex_ratio.females_per_1000_males", {
  1951: { v: [900, 950, null], status: { "2": "not-available" } },
  1971: { v: [940, 930, 900] },
});
const docs = {
  "pop.persons": persons,
  "growth.pct": growth,
  "sex_ratio.females_per_1000_males": ratio,
};

describe("the change map (F-03)", () => {
  it("has a change variable for population, density and sex ratio, not for growth", () => {
    expect(changeVar("pop.persons")).toBe(CHANGE_PERSONS);
    expect(changeVar("density.persons_per_km2")).toBe(CHANGE_PERSONS);
    expect(changeVar("sex_ratio.females_per_1000_males")).toBe(CHANGE_SEX_RATIO);
    expect(changeVar("growth.pct")).toBeNull();
  });

  it("gives the average change per year, compound, and the parts it comes from", () => {
    const c = changeDoc(docs, CHANGE_PERSONS, 1951, 1971);
    const o = observation(c!.doc, 1971, 0);
    expect(o.value).toBeCloseTo((Math.pow(4, 1 / 20) - 1) * 100, 9);
    expect(o).toMatchObject({ year: 1971, baseYear: 1951, valueClass: "adjusted" });
    expect(c!.parts[0]).toMatchObject({ valueFrom: 100, valueTo: 400, yearFrom: 1951 });
  });

  it("gives no change where the area covered changed in between, and says why", () => {
    const o = observation(changeDoc(docs, CHANGE_PERSONS, 1951, 1971)!.doc, 1971, 1);
    expect(o).toMatchObject({ value: null, status: "not-applicable", notes: [COMPARE_NOTE] });
  });

  it("gives no change where either census has no figure", () => {
    const o = observation(changeDoc(docs, CHANGE_PERSONS, 1951, 1971)!.doc, 1971, 2);
    expect(o.value).toBeNull();
  });

  it("gives the sex ratio's change per ten years", () => {
    const o = observation(changeDoc(docs, CHANGE_SEX_RATIO, 1951, 1971)!.doc, 1971, 0);
    expect(o.value).toBeCloseTo(20, 9);
  });

  it("keeps a census count a count when both ends are counts", () => {
    const o = observation(changeDoc(docs, CHANGE_PERSONS, 1961, 1971)!.doc, 1971, 0);
    expect(o.valueClass).toBe("adjusted");
  });
});
