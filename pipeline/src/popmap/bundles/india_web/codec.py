"""Independent decoders for the web bundle, used by its checks.

The TopoJSON decoder follows the specification (github.com/topojson/topojson-specification)
and shares no code with the library that encodes, so a fault in one cannot hide in the other.
The values decoder rebuilds every observation from the columnar files exactly as the explorer
reads them.
"""

from typing import Any

import shapely


def decode_arcs(topology: dict[str, Any]) -> list[list[tuple[float, float]]]:
    """Absolute lon/lat positions for every arc (quantized arcs are delta-encoded)."""
    transform = topology.get("transform")
    arcs: list[list[tuple[float, float]]] = []
    for arc in topology["arcs"]:
        points: list[tuple[float, float]] = []
        x = y = 0.0
        for position in arc:
            if transform is None:
                points.append((float(position[0]), float(position[1])))
                continue
            x += position[0]
            y += position[1]
            points.append(
                (
                    x * transform["scale"][0] + transform["translate"][0],
                    y * transform["scale"][1] + transform["translate"][1],
                )
            )
        arcs.append(points)
    return arcs


def _line(indices: list[int], arcs: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    """Join arcs into one line. A negative index ~i means arc i reversed."""
    points: list[tuple[float, float]] = []
    for index in indices:
        arc = arcs[~index][::-1] if index < 0 else arcs[index]
        points.extend(arc if not points else arc[1:])
    return points


def decode_geometry(geometry: dict[str, Any], arcs: list[list[tuple[float, float]]]) -> Any:
    kind = geometry["type"]
    if kind == "Polygon":
        rings = [_line(r, arcs) for r in geometry["arcs"]]
        return shapely.Polygon(rings[0], rings[1:])
    if kind == "MultiPolygon":
        return shapely.MultiPolygon(
            [
                shapely.Polygon(_line(p[0], arcs), [_line(r, arcs) for r in p[1:]])
                for p in geometry["arcs"]
            ]
        )
    if kind == "LineString":
        return shapely.LineString(_line(geometry["arcs"], arcs))
    if kind == "MultiLineString":
        return shapely.MultiLineString([_line(part, arcs) for part in geometry["arcs"]])
    raise ValueError(f"unexpected TopoJSON geometry type {kind!r}")


def decode_object(topology: dict[str, Any], name: str) -> dict[str, Any]:
    """Decode one GeometryCollection into {feature id: shapely geometry}."""
    arcs = decode_arcs(topology)
    out: dict[str, Any] = {}
    for geometry in topology["objects"][name]["geometries"]:
        feature_id = geometry["properties"]["id"]
        if feature_id in out:
            raise ValueError(f"{name}: {feature_id} appears twice")
        out[feature_id] = decode_geometry(geometry, arcs)
    return out


def decode_values(doc: dict[str, Any], order: list[str]) -> dict[tuple[str, int], dict[str, Any]]:
    """Rebuild {(unit_id, census_round): observation fields} from one variable's file.

    Rows marked absent are left out, as they are in the dataset. The denominator is returned as
    an exception value or as the name of the rule that gives it ("rule"), and the round-trip
    check resolves the rules.
    """
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for key, block in doc["byRound"].items():
        rnd = int(key)
        bases = block.get("base", {})
        for i, uid in enumerate(order):
            k = str(i)
            status = block.get("status", {}).get(k, "value")
            if status == "absent":
                continue
            out[(uid, rnd)] = {
                "value": block["v"][i],
                "status": status,
                "value_class": block.get("classX", {}).get(k, block["class"]),
                "year": block.get("year", {}).get(k, rnd),
                "base_year": bases[k] if k in bases else (rnd - 10 if doc["hasBase"] else None),
                "flags": block.get("flags", {}).get(k, []),
                "note_ids": block.get("notes", {}).get(k, []),
                "method_id": block.get("method", {}).get(k, doc["method"]),
                "derived": doc["derived"],
                "basis": block["basis"][k] if k in block.get("basis", {}) else "rule",
            }
    return out
