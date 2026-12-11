import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import type { Locators, Note, Source } from "./data";
import { fakeDoc, fakeUnit } from "./fixtures";
import { provenance, type Bundle } from "./provenance";

const A02: Source = {
  title: "Table ZZ-2: Fake counts",
  publisher: "Fake publisher",
  licence: "None",
  census: "Fake census",
  columns: {
    "pop.persons": "column 5, “Persons”",
    "pop.males": "column 8, “Males”",
    "pop.females": "column 9, “Females”",
  },
  files: {
    "zz-file": {
      name: "zz.xls",
      sha256: "0".repeat(64),
      officialUrl: "https://example.invalid/zz.xls",
      archiveUrl: "https://example.invalid/archive/zz.xls",
      route: "internet-archive",
      retrievedAt: "2026-01-01",
      area: "Fake State",
    },
  },
};

const A01: Source = {
  title: "Table ZZ-1: Fake areas",
  publisher: "Fake publisher",
  licence: "None",
  census: "Fake census",
  columns: { area: "“Area”" },
  files: {
    "zz-areas": {
      name: "zz-areas.xls",
      sha256: "1".repeat(64),
      officialUrl: "https://example.invalid/zz-areas.xls",
      archiveUrl: null,
      route: "official",
      retrievedAt: "2026-01-01",
    },
  },
};

const locators: Locators = {
  "census-in-a02": { "1": { file: "zz-file", rows: { "1951": 17, "1961": 17 } } },
};

const notes: Record<string, Note> = {
  "zz.note.area": {
    source: "census-in-a02",
    file: "zz-file",
    marker: "*",
    text: "Fake footnote.",
    summary: "Fake.",
  },
};

// Unit 1: 4,00,000 people in 1951 (on 800 km², the area then covered) and 5,00,000 in 1961.
const bundle: Bundle = {
  units: [fakeUnit(0, "country"), fakeUnit(1)],
  docs: {
    "pop.persons": fakeDoc("pop.persons", {
      1951: { v: [null, 400000] },
      1961: { v: [null, 500000] },
    }),
    "pop.males": fakeDoc("pop.males", { 1961: { v: [null, 260000] } }),
    "pop.females": fakeDoc("pop.females", { 1961: { v: [null, 240000] } }),
    "density.persons_per_km2": fakeDoc(
      "density.persons_per_km2",
      {
        1951: { v: [null, 500], basis: { "1": 800 }, notes: { "1": ["zz.note.area"] } },
        1961: { v: [null, 500] },
      },
      { derived: true, method: "density.v1" },
    ),
    "growth.pct": fakeDoc(
      "growth.pct",
      { 1961: { v: [null, 25] } },
      { derived: true, method: "growth.pct.v1", hasBase: true },
    ),
    "growth.annual_pct": fakeDoc(
      "growth.annual_pct",
      { 1961: { v: [null, 2.2565182] } },
      { derived: true, method: "growth.annual.v1", hasBase: true },
    ),
    "sex_ratio.females_per_1000_males": fakeDoc(
      "sex_ratio.females_per_1000_males",
      { 1961: { v: [null, 923.0769] } },
      { derived: true, method: "sex_ratio.v1" },
    ),
  },
  notes,
  sources: { "census-in-a02": A02, "census-in-a01": A01 },
  locators,
};

beforeAll(() => {
  vi.stubGlobal("navigator", { language: "en-US" });
});
afterAll(() => {
  vi.unstubAllGlobals();
});

describe("provenance (F-05)", () => {
  it("points a count at its spreadsheet cell, with both links", () => {
    const p = provenance(bundle, "pop.persons", 1, 1961);
    expect(p?.exact).toBe("500,000");
    expect(p?.formula).toBeNull();
    expect(p?.cells).toEqual([
      {
        label: "Count",
        text: "Fake census, Table ZZ-2: Fake counts, Fake State. Row 17, column 5, “Persons”.",
        links: [
          { label: "Census website", href: "https://example.invalid/zz.xls" },
          { label: "Archived copy we used", href: "https://example.invalid/archive/zz.xls" },
          { label: "Source page", href: "/sources#census-in-a02" },
        ],
      },
    ]);
  });

  it("shows density as persons over the census area, with both cells", () => {
    const p = provenance(bundle, "density.persons_per_km2", 1, 1961);
    expect(p?.formula).toBe("= 500,000 persons ÷ 1,000.00 km²");
    expect(p?.cells.map((c) => c.label)).toEqual(["Persons", "Area"]);
    expect(p?.cells[1].text).toBe("Fake census, Table ZZ-1: Fake areas. Row 41, column “Area”.");
  });

  it("shows the census's own printed density for 2011 as a cross-check", () => {
    const b2 = {
      ...bundle,
      units: [bundle.units[0], { ...bundle.units[1], densityPublished: 500 }],
      docs: {
        ...bundle.docs,
        "pop.persons": fakeDoc("pop.persons", { 2011: { v: [null, 500000] } }),
        "density.persons_per_km2": fakeDoc(
          "density.persons_per_km2",
          { 2011: { v: [null, 500] } },
          { derived: true, method: "density.v1" },
        ),
      },
    };
    const p = provenance(b2, "density.persons_per_km2", 1, 2011);
    expect(p?.cells.at(-1)?.text).toBe(
      "The census itself prints 500 persons per km² for this district (Fake census, Table ZZ-1: Fake areas, row 41).",
    );
    expect(p?.methodHref).toBe("/methodology#density");
  });

  it("uses only the area then covered when the census did not cover the whole district", () => {
    const p = provenance(bundle, "density.persons_per_km2", 1, 1951);
    expect(p?.formula).toBe("= 400,000 persons ÷ 800.00 km²");
    expect(p?.cells[1]).toEqual({
      label: "Area",
      text: "Only the area the census then covered: 800.00 km² (see the note).",
      links: [],
    });
    expect(p?.notes.map((n) => n.text)).toEqual(["Fake footnote."]);
  });

  it("writes growth with both counts and the base year's cell", () => {
    const p = provenance(bundle, "growth.pct", 1, 1961);
    expect(p?.formula).toBe("= (500,000 − 400,000) ÷ 400,000 × 100");
    expect(p?.cells.map((c) => c.label)).toEqual(["Persons, 1961", "Persons, 1951"]);
  });

  it("writes growth per year as the compound rate, in per cent", () => {
    const p = provenance(bundle, "growth.annual_pct", 1, 1961);
    expect(p?.formula).toBe("= ((500,000 ÷ 400,000)^(1/10) − 1) × 100");
    expect(p?.exact).toBe("2.26");
    // The formula, worked through, gives the published figure.
    expect(((500000 / 400000) ** (1 / 10) - 1) * 100).toBeCloseTo(2.2565182, 6);
  });

  it("writes the sex ratio as females per 1,000 males", () => {
    const p = provenance(bundle, "sex_ratio.females_per_1000_males", 1, 1961);
    expect(p?.formula).toBe("= 240,000 females ÷ 260,000 males × 1,000");
    expect(p?.cells.map((c) => c.label)).toEqual(["Females", "Males"]);
  });

  it("says plainly when there is no figure", () => {
    const p = provenance(bundle, "pop.males", 1, 1951);
    expect(p).toMatchObject({ exact: "No figure", formula: null, cells: [] });
  });
});
