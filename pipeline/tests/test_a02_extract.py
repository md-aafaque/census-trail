"""Extractor tests on hand-made sheets. All names and numbers are obviously fake."""

from collections.abc import Sequence

import pytest

from popmap.sources.census_in_a02.extract import ExtractError, extract_sheet, parse_value

HEADER: list[list[object]] = [
    ["A - 2 DECADAL VARIATION IN POPULATION SINCE 1901 (TEST)", "", "", "", "", "", "", "", ""],
    ["State", "District", "Name", "Census Year", "Persons", "Variation", "", "Males", "Females"],
    ["Code", "Code", "", "", "", "Absolute", "Percentage", "", ""],
    [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
]
BLANK: list[object] = [""] * 9


def sheet(*body: Sequence[object]) -> list[list[object]]:
    return [*HEADER, *[list(row) for row in body]]


def test_reads_blocks_markers_and_notes() -> None:
    result = extract_sheet(
        sheet(
            ["99", "000", "TESTLAND", "  1901 $", 1000, "---", "---", 600, 400],
            ["", "", "", "*1911", "1,100", "+ 100", "+10.00", 650, 450],
            ["", "", "@", 1921.0, "N.A.", "NA", "N.A", "n.a.", "---"],
            BLANK,
            ["99", "001", "Fake North", 1901.0, 10, "\u2014", "\u2026", "*", "*"],
            ["", "", "District", "1911 #", 9, -1, -10.0, 5, 4],
            BLANK,
            ["", "", "Note: * test note", "", "", "", "", "", ""],
        ),
        expected_state="99",
    )
    first, second, third, district, district_1911 = result.rows
    assert (first.level, first.year, first.year_marker) == ("state", 1901, "$")
    assert first.variation_abs.status == "not-applicable"
    assert (second.year, second.year_marker, second.persons.value) == (1911, "*", 1100)
    assert (second.variation_abs.value, second.variation_pct.value) == (100, 10.0)
    assert third.row_marker == "@"
    assert {third.persons.status, third.males.status, third.females.status} == {"not-available"}
    assert district.area_name == "Fake North District"  # wrapped name joined on every row
    assert district_1911.area_name == "Fake North District"
    assert (district.males.status, district.males.marker) == ("not-available", "*")
    assert (district_1911.variation_abs.value, district_1911.year_marker) == (-1, "#")
    assert district.sheet_row == 9
    assert result.notes == [(12, "Note: * test note")]
    assert result.warnings == []


def test_accepts_known_source_defects_with_warnings() -> None:
    result = extract_sheet(
        sheet(
            ["99", "000", "TESTLAND", 1901.0, 10, 0.0, 0.0, 6, 4],
            BLANK,
            ["", "002", "Fake South", 1901.0, 10, "", "-", 6, 4],
        ),
        expected_state="99",
    )
    assert result.rows[1].state_code == "99"
    assert len(result.warnings) == 3


@pytest.mark.parametrize(
    ("body", "expected_state", "message"),
    [
        ([["99", "000", "T", 1901.0, 10, 5, 50.0, 6, 4]], "99", "first census year"),
        ([["98", "000", "T", 1901.0, 10, "-", "-", 6, 4]], "99", "state code 98"),
        ([["99", "001", "T", 1901.0, 10, "-", "-", 6, 4]], None, "district row"),
        ([["", "", "", 1901.0, 10, "-", "-", 6, 4]], "99", "without an area"),
        (
            [["99", "000", "T", 1911.0, 10, "-", "-", 6, 4], ["", "", "", 1901.0, 9, 1, 1, 5, 4]],
            "99",
            "does not follow",
        ),
        (
            [
                ["99", "000", "T", 1901.0, 10, "-", "-", 6, 4],
                ["x", "", "", "", "", "", "", "", ""],
                ["", "", "", 1911.0, 10, 0, 0, 6, 4],
            ],
            "99",
            "unexpected non-data row",
        ),
        ([["99", "000", "T", 1901.0, 10, "-", "-", 6, 4, "stray"]], "99", "beyond column"),
        ([["99", "000", "T", 1901.0, 10.5, "-", "-", 6, 4]], "99", "whole number"),
        ([["99", "000", "T", 1901.0, "ten", "-", "-", 6, 4]], "99", "no data rows"),
    ],
)
def test_rejects_anything_unexpected(
    body: list[list[object]], expected_state: str | None, message: str
) -> None:
    with pytest.raises(ExtractError, match=message):
        extract_sheet(sheet(*body), expected_state=expected_state)


def test_header_must_name_absolute_and_percentage_columns() -> None:
    swapped = [list(row) for row in HEADER]
    swapped[2][5], swapped[2][6] = "Percentage", "Absolute"
    with pytest.raises(ExtractError, match="header"):
        extract_sheet(
            [*swapped, ["99", "000", "T", 1901.0, 1, "-", "-", 1, 0]], expected_state="99"
        )


def test_parse_value_signs_separators_and_markers() -> None:
    assert parse_value("- 772,177", integral=True, where="t").value == -772177
    assert parse_value("+5.75", integral=False, where="t").value == 5.75
    star = parse_value("*6,000,001", integral=True, where="t")
    assert (star.value, star.marker, star.status) == (6000001, "*", "value")
    with pytest.raises(ExtractError):
        parse_value("12 people", integral=True, where="t")
