"""A-1 extractor tests on hand-made sheets. All names and numbers are obviously fake."""

from typing import Any

import pytest

from popmap.sources.census_in_a01.extract import ExtractError, extract_sheet

HEADER: list[list[object]] = [
    ["A-1 NUMBER OF VILLAGES, TOWNS, HOUSEHOLDS, POPULATION AND AREA (TEST)", *[""] * 14],
    [
        "State Code", "District Code", "Sub District Code", "India/ State/ District", "Name",
        "Total/ Rural/ Urban", "Number of villages", "", "Number of towns",
        "Number of households", "Population", "", "", "Area (In sq. km)",
        "Population per sq. km.",
    ],
    [
        "", "", "", "", "", "", "Inhabited", "Uninhabited", "", "", "Persons", "Males",
        "Females", "", "",
    ],
    [*(float(n) for n in range(1, 14)), 13.0, 14.0],
]  # fmt: skip


def line(**changes: Any) -> list[object]:
    """A valid fake row (a state's Total) with some cells replaced."""
    cells: dict[str, Any] = {
        "codes": ("99", "000", "00000"), "level": "STATE", "name": "FAKE STATE",
        "tru": "Total", "counts": (1, 0, 0, 1, 2, 1, 1), "area": 1.0, "density": 2.0,
    }  # fmt: skip
    cells.update(changes)
    return [
        *cells["codes"], cells["level"], cells["name"], cells["tru"], *cells["counts"],
        cells["area"], cells["density"],
    ]  # fmt: skip


def sheet(*body: list[object]) -> list[list[object]]:
    return [*HEADER, *body]


def test_reads_levels_codes_markers_and_notes() -> None:
    result = extract_sheet(
        sheet(
            line(codes=("00", "000", "00000"), level="INDIA", name="TESTLAND @&"),
            line(tru="Rural", area="NA", density="NA"),
            line(codes=(99.0, "001", "00000"), level="DISTRICT", tru="Urban"),
            line(codes=("99", "001", "00042"), level="SUB-DISTRICT", counts=(1, 0, 0, 1, 4, 2, 2)),
            [""] * 15,
            ["", "", "", "@ fake note for a test", *[""] * 11],
        )
    )
    india, state, district, block = result.rows
    assert (india.level, india.area_name, india.area_marker) == ("india", "TESTLAND", "@&")
    assert (india.tru, india.area_km2.value) == ("total", 1.0)
    assert (state.area_km2.status, state.density.status) == ("not-available", "not-available")
    assert district.state_code == "99"  # a numeric code cell is normalised
    assert (block.level, block.subdistrict_code, block.counts["persons"]) == (
        "subdistrict",
        "00042",
        4,
    )
    assert result.notes == [(10, "@ fake note for a test")]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"counts": (1, 0, 0, 1, 2.5, 1, 1)}, "whole number"),
        ({"counts": (1, 0, 0, 1, -2, 1, 1)}, "negative count"),
        ({"area": "n/a"}, "cannot read"),
        ({"codes": ("99", "001", "00000")}, "do not fit"),
        ({"level": "REGION"}, "unknown level"),
        ({"name": ""}, "without a name"),
    ],
)
def test_rejects_unexpected_cells(changes: dict[str, Any], message: str) -> None:
    with pytest.raises(ExtractError, match=message):
        extract_sheet(sheet(line(**changes), line()))


def test_rejects_a_stray_row_inside_the_table() -> None:
    stray: list[object] = ["", "", "", "something else", *[""] * 11]
    with pytest.raises(ExtractError, match="unexpected non-data row"):
        extract_sheet(sheet(line(), stray, line()))


def test_header_must_match() -> None:
    broken = [list(row) for row in HEADER]
    broken[1][13] = "Extent"
    with pytest.raises(ExtractError, match="header of column 14"):
        extract_sheet([*broken, line()])
