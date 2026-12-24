/**
 * Turn the bundle's TopoJSON into map features. Shared arcs make derived lines exact: state
 * borders are the arcs between districts of different states, and the limit of census
 * enumeration is the arcs between a district and a claim.
 */
import type { Feature, FeatureCollection, Geometry, MultiLineString, Point } from "geojson";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, GeometryObject, Topology } from "topojson-specification";
import type { Unit } from "../data";

/** Feature IDs on the map: a unit's index in units.json, or CLAIM_BASE + the claim's index. */
export const CLAIM_BASE = 10_000;

export interface UnitProps {
  uid: string;
  kind: "district" | "claim";
  state: string | null;
}

export interface MapGeometry {
  units: FeatureCollection<Geometry, UnitProps>;
  districtLines: Feature<MultiLineString>;
  stateLines: Feature<MultiLineString>;
  claimLimit: Feature<MultiLineString>;
  landBorder: Feature<Geometry>;
  coast: Feature<Geometry>;
  /** F-06: the claims' outer edge, and the lines of control (kind loc or lac), for their labels. */
  claimedBorder: Feature<Geometry>;
  control: FeatureCollection<Geometry, { kind: "loc" | "lac" }>;
  labels: FeatureCollection<Point, { name: string; level: string; area: number }>;
  bounds: [number, number, number, number];
}

type UnitObject = GeometryObject<{ id: string }>;

/** Build the map features at once (the overview: small). */
export function buildGeometry(topology: Topology, units: Unit[], claims: string[]): MapGeometry {
  const steps = build(topology, units, claims);
  for (;;) {
    const step = steps.next();
    if (step.done) return step.value;
  }
}

/**
 * Build the map features in steps, giving the page a turn between them, so that decoding the
 * detail never freezes the map the reader is already using.
 */
export async function buildGeometryInSteps(
  topology: Topology,
  units: Unit[],
  claims: string[],
): Promise<MapGeometry> {
  const steps = build(topology, units, claims);
  for (;;) {
    const step = steps.next();
    if (step.done) return step.value;
    await yieldToPage();
  }
}

function yieldToPage(): Promise<void> {
  const scheduler = (globalThis as { scheduler?: { yield?: () => Promise<void> } }).scheduler;
  return scheduler?.yield ? scheduler.yield() : new Promise((done) => setTimeout(done, 0));
}

function* build(
  topology: Topology,
  units: Unit[],
  claims: string[],
): Generator<void, MapGeometry, void> {
  const index = new Map(units.map((u, i) => [u.id, i]));
  const unitsObject = topology.objects.units as GeometryCollection<{ id: string }>;
  const linesObject = topology.objects.lines as GeometryCollection<{ id: string }>;

  const props = (g: UnitObject): UnitProps => {
    const uid = (g.properties as { id?: string } | undefined)?.id ?? "";
    const unit = units[index.get(uid) ?? -1];
    return claims.includes(uid)
      ? { uid, kind: "claim", state: null }
      : { uid, kind: "district", state: unit?.stateCode ?? null };
  };

  const decoded = feature(topology, unitsObject) as FeatureCollection<Geometry, { id: string }>;
  const unitFeatures = decoded.features.map((f, i) => {
    const p = props(unitsObject.geometries[i] as UnitObject);
    const id = p.kind === "claim" ? CLAIM_BASE + claims.indexOf(p.uid) : (index.get(p.uid) ?? -1);
    return { type: "Feature", id, geometry: f.geometry, properties: p } as Feature<
      Geometry,
      UnitProps
    >;
  });
  yield;

  const kindOf = (g: GeometryObject) => props(g as UnitObject);
  const lineFeature = (geometry: MultiLineString): Feature<MultiLineString> => ({
    type: "Feature",
    geometry,
    properties: {},
  });

  const districtLines = mesh(topology, unitsObject, (a, b) => {
    return a !== b && kindOf(a).kind === "district" && kindOf(b).kind === "district";
  });
  yield;
  const stateLines = mesh(topology, unitsObject, (a, b) => {
    const pa = kindOf(a);
    const pb = kindOf(b);
    return a !== b && pa.kind === "district" && pb.kind === "district" && pa.state !== pb.state;
  });
  yield;
  const claimLimit = mesh(topology, unitsObject, (a, b) => {
    return a !== b && (kindOf(a).kind === "claim") !== (kindOf(b).kind === "claim");
  });
  yield;

  const lines = feature(topology, linesObject) as FeatureCollection<Geometry, { id: string }>;
  const line = (id: string): Feature<Geometry> => {
    const found = lines.features.find((f) => f.properties.id === id);
    if (!found) throw new Error(`The bundle has no ${id} line`);
    return found;
  };

  const labels: MapGeometry["labels"] = {
    type: "FeatureCollection",
    features: units
      .filter((u) => u.label && u.level !== "country")
      .map((u) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: u.label as [number, number] },
        properties: { name: u.name, level: u.level, area: u.areaKm2 },
      })),
  };

  const bbox = topology.bbox ?? [68, 6, 98, 38];
  return {
    units: { type: "FeatureCollection", features: unitFeatures },
    districtLines: lineFeature(districtLines),
    stateLines: lineFeature(stateLines),
    claimLimit: lineFeature(claimLimit),
    landBorder: line("landBorder"),
    coast: line("coast"),
    claimedBorder: line("claimedBorder"),
    control: {
      type: "FeatureCollection",
      features: (["loc", "lac"] as const).map((kind) => ({
        type: "Feature" as const,
        geometry: line(kind).geometry,
        properties: { kind },
      })),
    },
    labels,
    bounds: [bbox[0], bbox[1], bbox[2], bbox[3]],
  };
}
