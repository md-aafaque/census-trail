import type { Topology } from "topojson-specification";
import { describe, expect, it } from "vitest";
import { fakeUnit } from "../fixtures";
import { buildGeometry, buildGeometryInSteps, CLAIM_BASE } from "./geometry";

/**
 * Three unit squares in a row: district 1 (state 01), district 2 (state 02) and a claim.
 * Arc 0 is the edge between the districts, arc 2 the edge between district 2 and the claim.
 */
const topology = {
  type: "Topology",
  bbox: [0, 0, 3, 1],
  arcs: [
    [
      [1, 0],
      [1, 1],
    ],
    [
      [1, 1],
      [0, 1],
      [0, 0],
      [1, 0],
    ],
    [
      [2, 0],
      [2, 1],
    ],
    [
      [1, 1],
      [2, 1],
    ],
    [
      [2, 0],
      [1, 0],
    ],
    [
      [2, 1],
      [3, 1],
      [3, 0],
      [2, 0],
    ],
  ],
  objects: {
    units: {
      type: "GeometryCollection",
      geometries: [
        { type: "Polygon", arcs: [[1, 0]], properties: { id: "zz.fake.district.001" } },
        { type: "Polygon", arcs: [[3, -3, 4, 0]], properties: { id: "zz.fake.district.002" } },
        { type: "Polygon", arcs: [[2, 5]], properties: { id: "zz.fake.claim.0" } },
      ],
    },
    lines: {
      type: "GeometryCollection",
      geometries: [
        { type: "LineString", arcs: [1], properties: { id: "landBorder" } },
        { type: "LineString", arcs: [5], properties: { id: "coast" } },
        { type: "LineString", arcs: [5], properties: { id: "claimedBorder" } },
        { type: "LineString", arcs: [2], properties: { id: "loc" } },
        { type: "LineString", arcs: [2], properties: { id: "lac" } },
      ],
    },
  },
} as unknown as Topology;

const units = [
  fakeUnit(0, "country"),
  fakeUnit(1, "district", { label: [0.5, 0.5] }),
  fakeUnit(2, "district", { stateCode: "02" }),
];
const claims = ["zz.fake.claim.0"];

/** The points a multi-line touches, sorted, whatever the direction of its parts. */
function points(lines: number[][][]): string[] {
  return lines
    .flat()
    .map((p) => p.join(","))
    .sort();
}

describe("buildGeometry", () => {
  const g = buildGeometry(topology, units, claims);

  it("numbers districts by their place in units.json, and claims after CLAIM_BASE", () => {
    expect(g.units.features.map((f) => f.id)).toEqual([1, 2, CLAIM_BASE]);
    expect(g.units.features.map((f) => f.properties)).toEqual([
      { uid: "zz.fake.district.001", kind: "district", state: "01" },
      { uid: "zz.fake.district.002", kind: "district", state: "02" },
      { uid: "zz.fake.claim.0", kind: "claim", state: null },
    ]);
  });

  it("derives each line from the shared arcs", () => {
    expect(points(g.districtLines.geometry.coordinates)).toEqual(["1,0", "1,1"]);
    expect(points(g.stateLines.geometry.coordinates)).toEqual(["1,0", "1,1"]);
    expect(points(g.claimLimit.geometry.coordinates)).toEqual(["2,0", "2,1"]);
  });

  it("keeps the bundle's land border and coast, labels and bounds", () => {
    expect(g.landBorder.properties).toEqual({ id: "landBorder" });
    expect(g.coast.properties).toEqual({ id: "coast" });
    expect(g.labels.features.map((f) => f.geometry.coordinates)).toEqual([[0.5, 0.5]]);
    expect(g.bounds).toEqual([0, 0, 3, 1]);
  });

  it("keeps the lines of control and the claimed border (F-06)", () => {
    expect(g.control.features.map((f) => f.properties.kind)).toEqual(["loc", "lac"]);
    expect(g.claimedBorder.properties).toEqual({ id: "claimedBorder" });
  });

  it("gives the same result when built in steps", async () => {
    expect(await buildGeometryInSteps(topology, units, claims)).toEqual(g);
  });
});
