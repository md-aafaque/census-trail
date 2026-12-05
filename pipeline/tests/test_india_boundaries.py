"""Geometry check tests on fake square districts (obviously not real places)."""

import geopandas as gpd
import shapely

from popmap.datasets.india_boundaries.build import Boundaries, _polygonal
from popmap.datasets.india_boundaries.checks import check_claims, check_overlaps, check_units


def square(x: float, y: float, size: float = 1.0) -> shapely.Polygon:
    return shapely.box(x, y, x + size, y + size)


def boundaries(
    shapes: dict[str, shapely.Geometry], claims: dict[str, shapely.Geometry]
) -> Boundaries:
    districts = gpd.GeoDataFrame(
        {"unit_id": list(shapes), "name": list(shapes), "deviation_pct": [0.0] * len(shapes)},
        geometry=list(shapes.values()),
        crs="EPSG:4326",
    )
    claim_frame = gpd.GeoDataFrame(
        {"claim_id": list(claims)}, geometry=list(claims.values()), crs="EPSG:4326"
    )
    empty = gpd.GeoDataFrame({"unit_id": []}, geometry=[], crs="EPSG:4326")
    return Boundaries(
        districts=districts, states=empty, country=empty, claims=claim_frame, outline=empty
    )


def test_overlapping_districts_are_flagged_beyond_the_tolerance() -> None:
    touching = boundaries({"a": square(80, 20), "b": square(81, 20)}, {})
    assert check_overlaps(touching).findings == []
    overlapping = boundaries({"a": square(80, 20), "b": square(80.5, 20)}, {})  # about 5,000 km²
    assert [f.measure for f in check_overlaps(overlapping).findings] == ["overlap", "overlap"]


def test_claims_must_not_overlap_filled_districts() -> None:
    clear = boundaries({"a": square(80, 20)}, {"claim": square(82, 20)})
    assert check_claims(clear).findings == []
    clash = boundaries({"a": square(80, 20)}, {"claim": square(80.5, 20)})
    assert [f.area for f in check_claims(clash).findings] == ["claim"]


def test_units_need_one_valid_shape_each() -> None:
    bowtie = shapely.Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])  # self-intersecting
    result = check_units(boundaries({"a": bowtie}, {}))
    assert any(f.measure == "geometry" for f in result.findings)
    assert any(f.measure == "districts" for f in result.findings)  # not 640 districts
    assert shapely.is_valid(_polygonal(bowtie))
