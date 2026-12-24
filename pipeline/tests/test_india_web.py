"""Web bundle tests on fake units ("zz.test...": obviously not real places)."""

import json
from pathlib import Path
from typing import Any

import polars as pl
import pytest
import shapely

from popmap.bundles.india_web import ATOLLS, OVERVIEW_SIMPLIFY_M
from popmap.bundles.india_web.checks import Bundle, border_offsets, check_official_border
from popmap.bundles.india_web.codec import decode_object, decode_values
from popmap.bundles.india_web.data import build_values, unit_order
from popmap.bundles.india_web.geometry import _simplify, _split_outline
from popmap.sources import natural_earth

ORDER_UNITS = pl.DataFrame(
    {
        "unit_id": ["zz.test.district.002", "zz.test.country.00", "zz.test.district.001"],
        "level": ["district", "country", "district"],
        "state_code": ["01", "00", "01"],
        "district_code": ["002", "000", "001"],
        "area_km2": [20.0, 30.0, 10.0],
    }
)


def test_units_are_ordered_country_then_codes() -> None:
    assert unit_order(ORDER_UNITS) == [
        "zz.test.country.00",
        "zz.test.district.001",
        "zz.test.district.002",
    ]


def test_topojson_decoder_joins_quantized_arcs_and_reverses_negative_indices() -> None:
    # Two unit squares side by side; arc 1 is their shared edge. Quantized: deltas, scale 1.
    topology = {
        "type": "Topology",
        "transform": {"scale": [1, 1], "translate": [10, 20]},
        "arcs": [
            [[1, 0], [-1, 0], [0, 1], [1, 0]],  # (11,20) → (10,20) → (10,21) → (11,21)
            [[1, 1], [0, -1]],  # (11,21) → (11,20): the shared edge
            [[1, 0], [1, 0], [0, 1], [-1, 0]],  # (11,20) → (12,20) → (12,21) → (11,21)
        ],
        "objects": {
            "units": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Polygon", "arcs": [[0, 1]], "properties": {"id": "west"}},
                    {"type": "Polygon", "arcs": [[2, -2]], "properties": {"id": "east"}},
                ],
            }
        },
    }
    shapes = decode_object(topology, "units")
    assert shapes["west"].equals(shapely.box(10, 20, 11, 21))
    assert shapes["east"].equals(shapely.box(11, 20, 12, 21))
    assert shapely.coverage_is_valid([shapes["west"], shapes["east"]])


def _row(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "unit_id": "zz.test.district.001",
        "var_id": "density.persons_per_km2",
        "year": 1951,
        "census_round": 1951,
        "base_year": None,
        "value": 1.5,
        "status": "value",
        "value_class": "adjusted",
        "derived": True,
        "method_id": "density.v1",
        "basis_value": 10.0,
        "note_ids": [],
        "flags": [],
    }
    base.update(kw)
    return base


def test_values_round_trip_with_every_kind_of_exception() -> None:
    order = unit_order(ORDER_UNITS)
    rows = [
        # India: the default class, with a flag and a note, and an off-round actual year.
        _row(unit_id="zz.test.country.00", value=3.25, basis_value=30.0,
             flags=["partial-coverage"], note_ids=["zz.note"], year=1950),
        # district 001: estimated by the source, with a denominator that is not its area.
        _row(value_class="source-estimated", basis_value=7.5),
        # district 002: no figure. Its row exists with a status.
        _row(unit_id="zz.test.district.002", value=None, status="not-available",
             basis_value=20.0),
        # growth for one unit only: the others are absent; a base year that is not round-10.
        _row(var_id="growth.pct", value=12.5, base_year=1941, method_id="growth.pct.v1",
             basis_value=None),
        _row(var_id="growth.pct", census_round=1961, year=1961, value=4.0, base_year=1949,
             method_id="growth.comparable.v1", basis_value=None),
    ]  # fmt: skip
    obs = pl.DataFrame(rows, schema_overrides={"year": pl.Int16, "census_round": pl.Int16})
    docs = build_values(obs, ORDER_UNITS, order)
    assert set(docs) == {"density.persons_per_km2", "growth.pct"}
    assert docs["growth.pct"]["rounds"] == [1951, 1961]

    for var, doc in docs.items():
        decoded = decode_values(doc, order)
        expected = [r for r in rows if r["var_id"] == var]
        assert len(decoded) == len(expected), var
        for row in expected:
            record = decoded[(str(row["unit_id"]), int(str(row["census_round"])))]
            for name in ("value", "status", "value_class", "year", "base_year", "method_id"):
                assert record[name] == row[name], (var, name)
            assert record["flags"] == row["flags"]
            assert record["note_ids"] == row["note_ids"]
    density = decode_values(docs["density.persons_per_km2"], order)
    assert density[("zz.test.district.001", 1951)]["basis"] == 7.5  # an exception
    assert density[("zz.test.country.00", 1951)]["basis"] == "rule"  # the unit's area


# Test vectors shared with the web app's decoder (apps/web/src/explorer/data.test.ts).
CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "india-web-values.json"


def test_decoder_meets_the_contract_shared_with_the_web_app() -> None:
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    order, doc = contract["order"], contract["doc"]
    decoded = decode_values(doc, order)
    assert len(decoded) == len(contract["expected"])
    for e in contract["expected"]:
        assert decoded[(order[e["unit"]], e["round"])] == {
            "value": e["value"],
            "status": e["status"],
            "value_class": e["valueClass"],
            "year": e["year"],
            "base_year": e["baseYear"],
            "flags": e["flags"],
            "note_ids": e["notes"],
            "method_id": e["method"],
            "derived": doc["derived"],
            "basis": e["basis"],
        }, (e["unit"], e["round"])
    for unit, census_round in contract["absent"]:
        assert (order[unit], census_round) not in decoded


def test_channels_between_islands_are_coast_not_land_border() -> None:
    def box(x0: float, y0: float, x1: float, y1: float) -> shapely.Polygon:  # km, a made-up delta
        return shapely.box(9e6 + x0 * 1e3, 2e6 + y0 * 1e3, 9e6 + x1 * 1e3, 2e6 + y1 * 1e3)

    # An island in the corner between the sea (south) and a neighbour (east). 1 km channels part it
    # from the mainland on its other two sides, and meet in a basin too wide to be a channel. The
    # land layer fills all of it in.
    mainland = shapely.union_all([box(0, 0, 50, 200), box(0, 101, 100, 200)])
    island = shapely.difference(box(51, 0, 100, 100), box(51, 90, 61, 100))
    outline = shapely.union_all([mainland, island])
    land = box(0, 0, 300, 200)
    border, coast = _split_outline(outline, land, shapely.LineString())
    assert 195e3 < border.length < 205e3  # the 200 km that face the neighbour
    assert border.length + coast.length == pytest.approx(outline.boundary.length)

    # A stretch known to be border is one, though the land layer has sea beyond it: here the first
    # 10 km of the south coast, and the 1 km of outline that lies within reach of each end.
    known = shapely.LineString([(9e6, 2e6), (9e6 + 10e3, 2e6)])
    longer, _ = _split_outline(outline, land, known)
    assert longer.length == pytest.approx(border.length + 12e3)


def test_the_overview_draws_borders_coarser_but_keeps_small_atolls() -> None:
    teeth = [(10e3 + 1e3 * (i % 2), 1e3 * i) for i in range(21)]  # an edge that two shapes share
    west = shapely.Polygon([(0, 20e3), (0, 0), *teeth])
    east = shapely.Polygon([(30e3, 0), (30e3, 20e3), *reversed(teeth)])
    atoll = shapely.Point(60e3, 10e3).buffer(2e3, quad_segs=2)  # eight sides, 11 km²
    coarse = _simplify(["west", ATOLLS, "east"], [west, atoll, east], OVERVIEW_SIMPLIFY_M)
    assert shapely.coverage_is_valid(coarse)
    assert shapely.get_num_coordinates(coarse[0]) < shapely.get_num_coordinates(west) / 2
    assert shapely.equals(coarse[1], atoll)
    unnamed = _simplify(["west", "atoll", "east"], [west, atoll, east], OVERVIEW_SIMPLIFY_M)
    assert unnamed[1].area < 0.8 * atoll.area  # what the exception prevents


def test_the_drawn_border_is_measured_to_the_nearest_part_of_the_official_outline() -> None:
    official = shapely.union(shapely.box(0, 0, 9e3, 9e3), shapely.box(5e4, 0, 6e4, 1e3))
    drawn = shapely.LineString([(0, 0), (0, 5e3), (-3e3, 5e3)])  # 5 km on the outline, 3 km off it
    _, metres = border_offsets(drawn, official)
    assert list(metres) == [0, 0, 0, 0, 0, 0, 1000, 2000]  # one point per km


def test_a_border_drawn_far_from_the_official_outline_is_flagged() -> None:
    def bundle(border_lon: float) -> Bundle:
        lines = {
            "landBorder": [[border_lon, 20], [border_lon, 21]],
            "claimedBorder": [[80, 21], [81, 21]],
        }
        topology = {
            "arcs": list(lines.values()),
            "objects": {
                "lines": {
                    "geometries": [
                        {"type": "LineString", "arcs": [i], "properties": {"id": name}}
                        for i, name in enumerate(lines)
                    ]
                }
            },
        }
        file = json.dumps(topology).encode()
        rest: dict[str, Any] = dict.fromkeys(
            ("geometry", "units", "values", "notes", "sources", "locators", "observations")
        )
        return Bundle(
            **rest,
            files={"geo.topo.json": file, "geo-overview.topo.json": file},
            published_units=pl.DataFrame(),
            official=shapely.box(80, 20, 81, 21),
        )

    assert check_official_border(bundle(80.0)).findings == []
    assert check_official_border(bundle(79.98)).findings == []  # about 2 km west of it
    flagged = check_official_border(bundle(79.9)).findings  # about 10 km west of it
    assert [f.area for f in flagged] == ["landBorder", "landBorder"]  # the detail and the overview


def test_natural_earth_files_come_from_its_own_host() -> None:
    specs = natural_earth.file_specs()
    assert [s.key for s in specs] == ["land-10m", "boundary-lines-land-10m"]
    for spec in specs:
        assert spec.official_url.startswith("https://naciscdn.org/naturalearth/10m/")
        assert spec.expected_formats == frozenset({"shapefile-zip"})
