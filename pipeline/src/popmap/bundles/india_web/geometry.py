"""The geometry half of the web bundle.

Steps, each measured and reported:
1. Clean the published districts and claims into a valid polygonal coverage. Neighbours then
   share exactly identical edges; the slivers between and over them are resolved.
2. Simplify the coverage, keeping shared edges identical (no gaps or overlaps can appear).
3. Split India's outline into land border and coast, using Natural Earth land.
4. Place a label point inside each district and state.
5. Encode districts, claims and the two outline lines as one TopoJSON topology.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import shapely
from shapely.geometry.base import BaseGeometry
from shapely.ops import polylabel
from topojson.core.topology import Topology

from popmap.bundles.india_web import (
    GAP_M,
    LAND_BUFFER_M,
    NEIGHBOUR_MIN_AREA_M2,
    NEIGHBOUR_MIN_HALF_WIDTH_M,
    QUANTIZATION,
    SIMPLIFY_M,
    SNAP_M,
)
from popmap.datasets.india_boundaries.build import EQUAL_AREA

WEB = "EPSG:3857"
LONLAT = "EPSG:4326"
REGION = (55.0, -5.0, 110.0, 45.0)  # lon/lat box around South Asia, for Natural Earth land
REPORT_MOVED_KM2 = 0.001  # list every shape that the cleaning moved by at least 1,000 m²


@dataclass
class Geometry:
    topology: dict[str, Any]
    ids: list[str]  # district unit IDs, then claim IDs, in coverage order
    claims: set[str]
    published: list[BaseGeometry]  # EPSG:3857, as published
    simplified: list[BaseGeometry]  # EPSG:3857, as encoded (before quantization)
    repairs: list[dict[str, Any]]
    labels: dict[str, tuple[float, float]]
    line_km: dict[str, float]
    problems: list[str] = field(default_factory=list)


def _largest(geom: shapely.Geometry) -> shapely.Polygon:
    parts = [g for g in shapely.get_parts(geom) if isinstance(g, shapely.Polygon)]
    return max(parts, key=lambda g: g.area)


def _label(geom: shapely.Geometry) -> shapely.Point:
    part = _largest(geom)
    point: shapely.Point = polylabel(part, tolerance=max(part.area**0.5 / 200, 50.0))
    return point


def _lines(geom: shapely.Geometry) -> shapely.MultiLineString:
    parts = [g for g in shapely.get_parts(geom) if isinstance(g, shapely.LineString) and g.length]
    merged = shapely.line_merge(shapely.MultiLineString(parts))
    return shapely.MultiLineString(
        [g for g in shapely.get_parts(merged) if isinstance(g, shapely.LineString)]
    )


def _km(geom: shapely.Geometry) -> float:
    length: float = gpd.GeoSeries([geom], crs=WEB).to_crs(EQUAL_AREA).length.iloc[0]
    return round(length / 1000, 1)


def build_geometry(boundaries: Path, ne_zip: Path) -> Geometry:
    problems: list[str] = []
    districts = gpd.read_parquet(boundaries / "districts.parquet")
    claims = gpd.read_parquet(boundaries / "claims.parquet")
    ids = [str(u) for u in districts["unit_id"]] + [str(c) for c in claims["claim_id"]]
    published = list(
        gpd.GeoSeries(list(districts.geometry) + list(claims.geometry), crs=LONLAT).to_crs(WEB)
    )

    cleaned = list(
        shapely.coverage_clean(
            np.asarray(published, dtype=object),
            gap_width=GAP_M,
            snapping_distance=SNAP_M,
            merge_strategy="longest_border",
        )
    )
    if not shapely.coverage_is_valid(np.asarray(cleaned, dtype=object)):
        problems.append("the cleaned shapes are not a valid coverage")

    before = gpd.GeoSeries(published, crs=WEB).to_crs(EQUAL_AREA)
    after = gpd.GeoSeries(cleaned, crs=WEB).to_crs(EQUAL_AREA)
    repairs = []
    for uid, old, new in zip(ids, before, after, strict=True):
        moved = old.symmetric_difference(new).area / 1e6
        if moved >= REPORT_MOVED_KM2:
            repairs.append(
                {
                    "id": uid,
                    "km2_before": round(old.area / 1e6, 3),
                    "km2_after": round(new.area / 1e6, 3),
                    "moved_km2": round(moved, 4),
                }
            )

    simplified = list(
        shapely.coverage_simplify(
            np.asarray(cleaned, dtype=object), SIMPLIFY_M, simplify_boundary=True
        )
    )

    # India's outline, split into land border and coast.
    outline = shapely.coverage_union_all(np.asarray(simplified, dtype=object))
    land = gpd.read_file(f"zip://{ne_zip.as_posix()}").clip(shapely.box(*REGION)).to_crs(WEB)
    # Natural Earth's generalised coast and ours differ, so land minus India leaves slivers
    # along India's own coast and patches over estuaries. Real neighbours are countries: keep
    # only pieces that are large and survive an inward buffer. They touch the border exactly.
    leftover = shapely.get_parts(shapely.union_all(list(land.geometry)).difference(outline))
    neighbours = shapely.union_all(
        [
            part
            for part in leftover
            if part.area >= NEIGHBOUR_MIN_AREA_M2
            and not part.buffer(-NEIGHBOUR_MIN_HALF_WIDTH_M).is_empty
        ]
    )
    near = neighbours.buffer(LAND_BUFFER_M)
    land_border = _lines(outline.boundary.intersection(near))
    coast = _lines(outline.boundary.difference(near))

    labels: dict[str, tuple[float, float]] = {}
    points: dict[str, shapely.Point] = {}
    n_districts = len(districts)
    for uid, geom in zip(ids[:n_districts], cleaned[:n_districts], strict=True):
        points[uid] = _label(geom)
    states = gpd.GeoDataFrame(
        {"state": list(districts["state_code"])}, geometry=cleaned[:n_districts], crs=WEB
    ).dissolve(by="state")
    for code, geom in zip(states.index, states.geometry, strict=True):
        points[f"in.c2011.state.{code}"] = _label(geom)
    to_lonlat = gpd.GeoSeries(list(points.values()), crs=WEB).to_crs(LONLAT)
    for uid, point in zip(points, to_lonlat, strict=True):
        labels[uid] = (float(shapely.get_x(point)), float(shapely.get_y(point)))

    units = gpd.GeoDataFrame(
        {"id": ids}, geometry=gpd.GeoSeries(simplified, crs=WEB).to_crs(LONLAT), crs=LONLAT
    )
    lines = gpd.GeoDataFrame(
        {"id": ["landBorder", "coast"]},
        geometry=gpd.GeoSeries([land_border, coast], crs=WEB).to_crs(LONLAT),
        crs=LONLAT,
    )
    topo = Topology(
        [units, lines],
        object_name=["units", "lines"],
        prequantize=QUANTIZATION,
        topology=True,
        toposimplify=False,
        shared_coords=True,
    )
    return Geometry(
        topology=topo.to_dict(),
        ids=ids,
        claims={str(c) for c in claims["claim_id"]},
        published=published,
        simplified=simplified,
        repairs=repairs,
        labels=labels,
        line_km={"landBorder": _km(land_border), "coast": _km(coast)},
        problems=problems,
    )
