"""The geometry half of the web bundle.

Steps, each measured and reported:
1. Clean the published districts and claims into a valid polygonal coverage. Neighbours then
   share exactly identical edges; the slivers between and over them are resolved.
2. Simplify the coverage, keeping shared edges identical (no gaps or overlaps can appear). This
   is done twice: the detail, and a coarser overview for the explorer's first view, in which
   only the small atolls of Lakshadweep keep their detail.
3. Split India's outline into land border and coast, using Natural Earth land and, at Sir Creek,
   the Survey of India's border.
4. Place a label point inside each district and state.
5. Encode districts, claims and the two outline lines as one TopoJSON topology per resolution.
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
    ATOLLS,
    CLAIM_AKSAI_CHIN,
    CLAIM_PAKISTAN_CHINA,
    GAP_M,
    LAND_BUFFER_M,
    LOC_MATCH_M,
    NEIGHBOUR_MIN_AREA_M2,
    NEIGHBOUR_MIN_HALF_WIDTH_M,
    OVERVIEW_SIMPLIFY_M,
    QUANTIZATION,
    SIMPLIFY_M,
    SNAP_M,
)
from popmap.datasets.india_boundaries.build import EQUAL_AREA, SURVEY_SIR_CREEK

WEB = "EPSG:3857"
LONLAT = "EPSG:4326"
REGION = (55.0, -5.0, 110.0, 45.0)  # lon/lat box around South Asia, for Natural Earth land
REPORT_MOVED_KM2 = 0.001  # list every shape that the cleaning moved by at least 1,000 m²


@dataclass
class Resolution:
    """One simplification of the coverage, encoded."""

    simplify_m: float
    topology: dict[str, Any]
    simplified: list[BaseGeometry]  # EPSG:3857, as encoded (before quantization)
    line_km: dict[str, float]


@dataclass
class Geometry:
    detail: Resolution
    overview: Resolution
    ids: list[str]  # district unit IDs, then claim IDs, in coverage order
    claims: set[str]
    published: list[BaseGeometry]  # EPSG:3857, as published
    repairs: list[dict[str, Any]]
    labels: dict[str, tuple[float, float]]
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


def _countries(land: BaseGeometry) -> BaseGeometry:
    """The pieces of land that are large and survive an inward buffer: countries, not slivers."""
    return shapely.union_all(
        [
            part
            for part in shapely.get_parts(land)
            if part.area >= NEIGHBOUR_MIN_AREA_M2
            and not part.buffer(-NEIGHBOUR_MIN_HALF_WIDTH_M).is_empty
        ]
    )


def _neighbours(outline: BaseGeometry, land: BaseGeometry) -> BaseGeometry:
    """The countries next to India, touching the outline exactly.

    Natural Earth's generalised coast and ours differ, so land minus India also leaves slivers
    along India's own coast and patches over estuaries. And it draws the Sundarbans and the creeks
    of Kutch as solid land, joined to the neighbour's: taken as a neighbour, every channel between
    India's own islands would get a land border along both banks. So whatever the sea reaches
    without crossing India or a country is water. Narrow gaps count as passable at first; those
    the sea does not reach, on the land border, go back to the neighbour.
    """
    half = NEIGHBOUR_MIN_HALF_WIDTH_M
    beyond = land.difference(outline)
    solid = _countries(beyond.difference(outline.buffer(half).buffer(-half)))
    region = gpd.GeoSeries([shapely.box(*REGION)], crs=LONLAT).to_crs(WEB).iloc[0]
    sea = region.difference(shapely.union(land, outline))
    shapely.prepare(sea)
    # The metre of overlap closes hairline cracks between two shapes that share an edge.
    passable = region.difference(shapely.union(outline, solid.buffer(SNAP_M)))
    water = [part for part in shapely.get_parts(passable) if sea.intersects(part)]
    return _countries(beyond.difference(shapely.union_all(water)))


def _split_outline(
    outline: BaseGeometry, land: BaseGeometry, border: BaseGeometry
) -> tuple[shapely.MultiLineString, shapely.MultiLineString]:
    """India's outline as (land border, coast), using land beyond India to find neighbours.

    `border` is known to be land border whatever lies beyond it: Natural Earth has open sea at
    the mouth of Sir Creek.
    """
    near = shapely.union(_neighbours(outline, land), border).buffer(LAND_BUFFER_M)
    return _lines(outline.boundary.intersection(near)), _lines(outline.boundary.difference(near))


def _control_lines(
    ids: list[str], simplified: list[BaseGeometry], outline: BaseGeometry, ne_loc: BaseGeometry
) -> dict[str, shapely.MultiLineString]:
    """F-06: the Line of Control, the Line of Actual Control and the claimed border.

    All three are stretches of our own shapes' edges, so they line up with the hatched claims:
    - loc: where the Pakistan-and-China claim meets India's districts, within LOC_MATCH_M of
      Natural Earth's "Line of control"
    - lac: where LSIB's Aksai Chin disputed area meets Leh
    - claimedBorder: the claims' outer edge, India's claimed boundary beyond what it administers
    """
    index = {uid: i for i, uid in enumerate(ids)}
    claim_ids = [uid for uid in ids if uid in (CLAIM_PAKISTAN_CHINA, CLAIM_AKSAI_CHIN)]
    districts = shapely.coverage_union_all(
        np.asarray(
            [g for uid, g in zip(ids, simplified, strict=True) if uid not in claim_ids],
            dtype=object,
        )
    )
    edge = {
        uid: _lines(districts.boundary.intersection(simplified[index[uid]].boundary))
        for uid in claim_ids
    }
    claims = shapely.union_all([simplified[index[uid]] for uid in claim_ids])
    return {
        "loc": _lines(edge[CLAIM_PAKISTAN_CHINA].intersection(ne_loc.buffer(LOC_MATCH_M))),
        "lac": edge[CLAIM_AKSAI_CHIN],
        "claimedBorder": _lines(
            outline.boundary.intersection(claims.boundary).difference(districts)
        ),
    }


def _simplify(ids: list[str], shapes: list[BaseGeometry], metres: float) -> list[BaseGeometry]:
    """The coverage drawn coarser, with shared edges kept identical and the atolls in detail."""
    simplified = np.array(shapes, dtype=object)
    atolls = np.array([uid == ATOLLS for uid in ids])
    for group, tolerance in ((~atolls, metres), (atolls, SIMPLIFY_M)):
        simplified[group] = shapely.coverage_simplify(
            simplified[group], tolerance, simplify_boundary=True
        )
    return list(simplified)


def _encode(
    ids: list[str],
    cleaned: list[BaseGeometry],
    land: BaseGeometry,
    border: BaseGeometry,
    simplify_m: float,
    ne_loc: BaseGeometry,
) -> Resolution:
    simplified = _simplify(ids, cleaned, simplify_m)
    outline = shapely.coverage_union_all(np.asarray(simplified, dtype=object))
    land_border, coast = _split_outline(outline, land, border)
    control = _control_lines(ids, simplified, outline, ne_loc)
    # The claimed border is drawn on its own (worldview setting), so the land border leaves it out.
    land_border = _lines(land_border.difference(control["claimedBorder"].buffer(1.0)))
    units = gpd.GeoDataFrame(
        {"id": ids}, geometry=gpd.GeoSeries(simplified, crs=WEB).to_crs(LONLAT), crs=LONLAT
    )
    lines = gpd.GeoDataFrame(
        {"id": ["landBorder", "coast", *control]},
        geometry=gpd.GeoSeries([land_border, coast, *control.values()], crs=WEB).to_crs(LONLAT),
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
    return Resolution(
        simplify_m=simplify_m,
        topology=topo.to_dict(),
        simplified=simplified,
        line_km={
            "landBorder": _km(land_border),
            "coast": _km(coast),
            **{k: _km(v) for k, v in control.items()},
        },
    )


def build_geometry(boundaries: Path, ne_zip: Path, ne_lines_zip: Path) -> Geometry:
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

    land_frame = gpd.read_file(f"zip://{ne_zip.as_posix()}").clip(shapely.box(*REGION))
    land = shapely.union_all(list(land_frame.to_crs(WEB).geometry))
    lines_frame = gpd.read_file(f"zip://{ne_lines_zip.as_posix()}")
    ne_loc = shapely.union_all(
        list(
            lines_frame[lines_frame["FEATURECLA"].str.startswith("Line of control")]
            .to_crs(WEB)
            .geometry
        )
    )
    outlines = gpd.read_parquet(boundaries / "outline.parquet").to_crs(WEB)
    creek = outlines.set_index("outline_id").geometry[SURVEY_SIR_CREEK]
    detail = _encode(ids, cleaned, land, creek, SIMPLIFY_M, ne_loc)
    overview = _encode(ids, cleaned, land, creek, OVERVIEW_SIMPLIFY_M, ne_loc)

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

    return Geometry(
        detail=detail,
        overview=overview,
        ids=ids,
        claims={str(c) for c in claims["claim_id"]},
        published=published,
        repairs=repairs,
        labels=labels,
        problems=problems,
    )
