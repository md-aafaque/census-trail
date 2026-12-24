"""Geometry check tests on fake square districts (obviously not real places)."""

import geopandas as gpd
import shapely

from popmap.datasets.india_boundaries.build import (
    SURVEY_OUTLINE,
    Boundaries,
    _polygonal,
    cut_out,
    joined,
    stretch,
    without_outliers,
)
from popmap.datasets.india_boundaries.checks import (
    check_claims,
    check_overlaps,
    check_stranded,
    check_stray_land,
    check_units,
)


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


def test_only_pieces_wholly_outside_the_official_outline_are_left_out() -> None:
    inside, across, outside = square(80.1, 20.1, 0.2), square(80.9, 20.9, 0.2), square(82, 20)
    kept = without_outliers(shapely.union_all([inside, across, outside]), square(80, 20))
    assert shapely.equals(kept, shapely.union_all([inside, across]))


def test_a_reef_is_left_out_but_an_island_the_official_outline_lacks_stays() -> None:
    official, inside = square(80, 20), square(80.1, 20.1, 0.2)
    reef, island = square(82, 20, 0.2), square(83, 20, 0.2)
    # The second point is on official land, so the piece there stays whatever the list says.
    at = shapely.multipoints([(82.1, 20.1), (80.2, 20.2)])
    kept = without_outliers(shapely.union_all([inside, reef, island]), official, at)
    assert shapely.equals(kept, shapely.union_all([inside, island]))


def test_a_stretch_of_the_official_outline_goes_the_shorter_way_round() -> None:
    official = shapely.union(shapely.box(0, 0, 10, 10), shapely.box(20, 0, 21, 1))
    west = stretch(official, shapely.Point(0, 1), shapely.Point(-1, 9))  # near it is enough
    assert shapely.equals(west, shapely.LineString([(0, 1), (0, 9)]))
    for corner, before, after in (  # wherever the ring happens to start
        ((0, 0), (0, 1), (1, 0)),
        ((10, 0), (9, 0), (10, 1)),
        ((10, 10), (10, 9), (9, 10)),
        ((0, 10), (1, 10), (0, 9)),
    ):
        around = stretch(official, shapely.Point(before), shapely.Point(after))
        assert shapely.equals(around, shapely.LineString([before, corner, after]))


def test_a_district_is_taken_up_to_the_official_border_and_its_creeks_closed_off() -> None:
    # It stops 1 short of the border, a creek opens on that side, and it has a lake of its own.
    lake = shapely.box(7, 7, 8, 8)
    district = shapely.box(1, 0, 10, 10) - shapely.box(1, 4, 5, 5) - lake
    strip = shapely.box(0, 1, 2, 9)
    whole = shapely.union(shapely.box(1, 0, 10, 10), strip)
    assert shapely.equals(joined(district, strip), whole - lake)


def test_a_claim_takes_the_pieces_it_strands_on_its_far_side() -> None:
    mainland, island = shapely.box(80, 20, 84, 21), square(90, 20)
    claim = shapely.box(82, 19, 83, 22)  # cuts the mainland in two: 2° west of it, 1° east
    filled, claimed = cut_out(shapely.union_all([mainland, island]), claim)
    assert shapely.equals(filled, shapely.union_all([shapely.box(80, 20, 82, 21), island]))
    assert shapely.equals(claimed, shapely.box(82, 20, 84, 21))


def test_a_filled_piece_stranded_behind_a_claim_is_flagged() -> None:
    claim: dict[str, shapely.Geometry] = {"claim": square(81, 20)}
    beside = boundaries({"a": square(80, 20), "b": square(82, 20)}, claim)
    assert check_stranded(beside).findings == []  # two districts, each whole
    split = shapely.union_all([square(80, 20), shapely.box(82, 20, 82.5, 21)])
    assert [f.area for f in check_stranded(boundaries({"a": split}, claim)).findings] == ["a"]


def test_a_large_piece_far_from_official_land_is_flagged() -> None:
    mainland, islet = square(80, 20), square(83, 20, 0.02)  # the islet is about 5 km²
    for reef, areas in ((square(81.01, 20, 0.2), []), (square(82, 20, 0.2), ["a"])):
        b = boundaries({"a": shapely.union_all([mainland, islet, reef])}, {})
        b.outline = gpd.GeoDataFrame(
            {"outline_id": [SURVEY_OUTLINE]}, geometry=[mainland], crs="EPSG:4326"
        )
        assert [f.area for f in check_stray_land(b).findings] == areas


def test_units_need_one_valid_shape_each() -> None:
    bowtie = shapely.Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])  # self-intersecting
    result = check_units(boundaries({"a": bowtie}, {}))
    assert any(f.measure == "geometry" for f in result.findings)
    assert any(f.measure == "districts" for f in result.findings)  # not 640 districts
    assert shapely.is_valid(_polygonal(bowtie))
