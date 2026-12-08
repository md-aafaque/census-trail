/** Bounding boxes for zooming to a place: districts from their shapes, states from their districts. */
import type { Geometry, Position } from "geojson";
import type { Unit } from "./data";
import type { MapGeometry } from "./map/geometry";

export type Bounds = [number, number, number, number];

function extend(b: Bounds, p: Position): Bounds {
  return [Math.min(b[0], p[0]), Math.min(b[1], p[1]), Math.max(b[2], p[0]), Math.max(b[3], p[1])];
}

function geometryBounds(g: Geometry, b: Bounds): Bounds {
  switch (g.type) {
    case "Polygon":
      return g.coordinates.flat().reduce(extend, b);
    case "MultiPolygon":
      return g.coordinates.flat(2).reduce(extend, b);
    default:
      return b;
  }
}

const EMPTY: Bounds = [Infinity, Infinity, -Infinity, -Infinity];

export function unitBounds(units: Unit[], geometry: MapGeometry): Map<string, Bounds> {
  const out = new Map<string, Bounds>();
  for (const f of geometry.units.features) {
    if (f.properties.kind !== "district") continue;
    out.set(f.properties.uid, geometryBounds(f.geometry, EMPTY));
  }
  for (const unit of units) {
    if (unit.level === "district") continue;
    let b = EMPTY;
    for (const d of units) {
      const db = out.get(d.id);
      if (d.level !== "district" || !db) continue;
      if (unit.level === "country" || d.parent === unit.id) {
        b = extend(extend(b, [db[0], db[1]]), [db[2], db[3]]);
      }
    }
    if (b[0] !== Infinity) out.set(unit.id, b);
  }
  return out;
}
