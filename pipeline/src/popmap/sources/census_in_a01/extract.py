"""Parse the Census 2011 Table A-1 workbook into tidy rows that trace back to their cells.

Layout, checked on 2026-12-05: sheet 'Sheet1' (Sheet2 and Sheet3 are empty); a title row;
two header rows; a row numbering the 15 columns '1 … 13, 13, 14' (the number 13 appears
twice in the source); then one row per area and Total/Rural/Urban, from India down to
sub-districts; notes follow the last row.

Columns: state, district and sub-district codes; level; name (footnote markers such as
'@&' follow the name); Total/Rural/Urban; inhabited and uninhabited villages; towns;
households; persons, males, females; area in km²; population per km².

Quirks handled: codes stored as text or as numbers (Hingalganj's state code is 19.0);
'NA' in the area and density columns. Anything else raises ExtractError.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

Cell = object
Level = Literal["india", "state", "district", "subdistrict"]
Tru = Literal["total", "rural", "urban"]

COLUMNS = 15
_ANCHOR = [str(n) for n in range(1, 14)] + ["13", "14"]
_HEADER_WORDS = (
    "state", "district", "sub district", "india", "name", "rural", "inhabited",
    "uninhabited", "towns", "households", "persons", "males", "females", "area", "per sq",
)  # fmt: skip
_LEVELS: dict[str, Level] = {
    "INDIA": "india",
    "STATE": "state",
    "DISTRICT": "district",
    "SUB-DISTRICT": "subdistrict",
}
_TRU: dict[str, Tru] = {"Total": "total", "Rural": "rural", "Urban": "urban"}
_NAME_MARKER = re.compile(r"^(?P<name>.*?)\s*(?P<marker>[@&$#^*]+)$")
COUNT_COLUMNS = (
    "villages_inhabited", "villages_uninhabited", "towns", "households",
    "persons", "males", "females",
)  # fmt: skip


class ExtractError(ValueError):
    """The sheet does not match the documented A-1 layout."""


@dataclass(frozen=True)
class Measure:
    value: float | None
    status: Literal["value", "not-available"]
    raw: str


@dataclass(frozen=True)
class A01Row:
    sheet_row: int  # 1-based, as a spreadsheet program shows it
    state_code: str
    district_code: str
    subdistrict_code: str
    level: Level
    area_name: str
    area_marker: str | None
    tru: Tru
    counts: dict[str, int]
    area_km2: Measure
    density: Measure


@dataclass
class SheetResult:
    rows: list[A01Row] = field(default_factory=list)
    notes: list[tuple[int, str]] = field(default_factory=list)


def _text(cell: Cell) -> str:
    if cell is None:
        return ""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return " ".join(str(cell).split())


def _code(cell: Cell, width: int) -> str | None:
    text = _text(cell)
    return text.zfill(width) if text.isascii() and text.isdigit() and len(text) <= width else None


def _is_data_row(row: Sequence[Cell]) -> bool:
    return _code(row[0], 2) is not None and _text(row[5]) in _TRU


def _count(cell: Cell, where: str) -> int:
    if isinstance(cell, int | float) and not isinstance(cell, bool) and float(cell).is_integer():
        if cell < 0:
            raise ExtractError(f"{where}: negative count {cell!r}")
        return int(cell)
    raise ExtractError(f"{where}: expected a whole number, got {cell!r}")


def _measure(cell: Cell, where: str) -> Measure:
    if isinstance(cell, int | float) and not isinstance(cell, bool):
        return Measure(float(cell), "value", str(cell))
    if _text(cell) == "NA":
        return Measure(None, "not-available", str(cell))
    raise ExtractError(f"{where}: cannot read {cell!r}")


def _check_levels(level: Level, district: str, subdistrict: str, state: str, where: str) -> None:
    expected = {
        "india": state == "00" and district == "000" and subdistrict == "00000",
        "state": state != "00" and district == "000" and subdistrict == "00000",
        "district": district != "000" and subdistrict == "00000",
        "subdistrict": district != "000" and subdistrict != "00000",
    }[level]
    if not expected:
        raise ExtractError(f"{where}: codes {state}/{district}/{subdistrict} do not fit {level}")


def extract_sheet(rows: Sequence[Sequence[Cell]]) -> SheetResult:
    padded = [list(row) + [""] * (COLUMNS - len(row)) for row in rows]
    anchor = next(
        (i for i, row in enumerate(padded[:10]) if [_text(c) for c in row[:COLUMNS]] == _ANCHOR),
        None,
    )
    if anchor is None:
        raise ExtractError("no column-number row (1 … 13, 13, 14) in the first 10 rows")
    for column, word in enumerate(_HEADER_WORDS):
        text = " ".join(_text(row[column]) for row in padded[1:anchor]).lower()
        if word not in text:
            raise ExtractError(f"header of column {column + 1} lacks {word!r}: {text!r}")
    data_rows = [i for i in range(anchor + 1, len(padded)) if _is_data_row(padded[i])]
    if not data_rows:
        raise ExtractError("no data rows")
    last, is_data = data_rows[-1], set(data_rows)
    result = SheetResult()
    for index in range(anchor + 1, last + 1):
        row, where = padded[index], f"row {index + 1}"
        if index not in is_data:
            if any(_text(cell) for cell in row):
                raise ExtractError(f"{where}: unexpected non-data row inside the table: {row}")
            continue
        if any(_text(cell) for cell in row[COLUMNS:]):
            raise ExtractError(f"{where}: content beyond column {COLUMNS}")
        state, district, subdistrict = (
            _code(row[0], 2),
            _code(row[1], 3),
            _code(row[2], 5),
        )
        if state is None or district is None or subdistrict is None:
            raise ExtractError(f"{where}: bad codes {row[:3]}")
        level = _LEVELS.get(_text(row[3]).upper())
        if level is None:
            raise ExtractError(f"{where}: unknown level {row[3]!r}")
        _check_levels(level, district, subdistrict, state, where)
        name = _text(row[4])
        if not name:
            raise ExtractError(f"{where}: area without a name")
        match = _NAME_MARKER.match(name)
        result.rows.append(
            A01Row(
                sheet_row=index + 1,
                state_code=state,
                district_code=district,
                subdistrict_code=subdistrict,
                level=level,
                area_name=match["name"] if match else name,
                area_marker=match["marker"] if match else None,
                tru=_TRU[_text(row[5])],
                counts={
                    column: _count(row[6 + offset], f"{where} col {7 + offset}")
                    for offset, column in enumerate(COUNT_COLUMNS)
                },
                area_km2=_measure(row[13], f"{where} col 14"),
                density=_measure(row[14], f"{where} col 15"),
            )
        )
    for index in range(last + 1, len(padded)):
        text = " ".join(_text(cell) for cell in padded[index] if _text(cell))
        if text:
            result.notes.append((index + 1, text))
    return result
