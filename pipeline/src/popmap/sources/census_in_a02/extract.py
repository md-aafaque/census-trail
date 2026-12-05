"""Parse Census 2011 Table A-02 spreadsheets into tidy rows that trace back to their cells.

Layout, checked on all 36 files on 2026-12-04: one sheet; a title row; header rows; a row
numbering the nine columns 1-9 (the anchor); then one block per area. A block's first row
holds the state code, district code ('000' = whole state, or India when the state code is
'00'), the area name and the first census year. Each following row is the next census year.
Blank rows separate blocks, and free-text notes follow the last block.

Quirks handled: markers before or after years ('1981 #', '*1901', '1991*'); marker-only
cells in the name column (Nagaland, Peren '@'); names wrapped over several rows; numbers
stored as text with signs and thousands separators; 'N.A', 'N.A.' and 'NA'; several
placeholders for "no preceding census" ('-', '---', an em dash, an ellipsis, blank).
Two source defects are accepted with a recorded warning: a 0 in the variation columns of a
first census year (Assam's Karbi Anglong, Maharashtra), and an area row with a district
code but no state code (Tamil Nadu's Nagapattinam), which takes the file's state code.
Anything else raises ExtractError: the extractor never guesses.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

Cell = object  # what the spreadsheet reader returns: str, int, float, bool, dates, None
Status = Literal["value", "not-available", "not-applicable"]
Level = Literal["india", "state", "district"]

COLUMNS = 9
_MARKS = r"[*@#$^+]"
_YEAR = re.compile(
    rf"^(?P<pre>{_MARKS}*)\s*(?P<year>1[89]\d\d|20[01]\d)(?:\.0)?\s*(?P<post>{_MARKS}*)$"
)
_NOT_AVAILABLE = re.compile(r"^n\.?\s*a\.?$", re.IGNORECASE)
_PLACEHOLDER = re.compile(r"^[-\u2013\u2014\u2026.]+$")  # -, ---, en/em dash, ellipsis
_MARKER_ONLY = re.compile(rf"^{_MARKS}+$")
_NUMBER = re.compile(
    rf"^(?P<marker>{_MARKS}*?)\s*(?P<sign>[+-]?)\s*(?P<digits>\d[\d,]*)(?P<fraction>\.\d+)?$"
)
_NAME_MARKER = re.compile(rf"^(?P<name>.*?)\s*(?P<marker>{_MARKS}+)$")
_HEADER_WORDS = (
    "state",
    "district",
    "",
    "year",
    "persons",
    "absolute",
    "percentage",
    "males",
    "females",
)


class ExtractError(ValueError):
    """The sheet does not match the documented A-02 layout."""


@dataclass(frozen=True)
class Parsed:
    value: float | None
    status: Status
    marker: str | None
    raw: str


@dataclass(frozen=True)
class A02Row:
    sheet_row: int  # 1-based, as a spreadsheet program shows it
    state_code: str
    district_code: str
    level: Level
    area_name: str
    area_marker: str | None  # footnote marker printed after the name, e.g. 'Nagaland ^'
    year: int
    year_marker: str | None
    row_marker: str | None
    persons: Parsed
    variation_abs: Parsed
    variation_pct: Parsed
    males: Parsed
    females: Parsed


@dataclass
class SheetResult:
    rows: list[A02Row] = field(default_factory=list)
    notes: list[tuple[int, str]] = field(default_factory=list)  # (sheet_row, text)
    warnings: list[str] = field(default_factory=list)


def _text(cell: Cell) -> str:
    if cell is None:
        return ""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return " ".join(str(cell).split())


def _code(cell: Cell, width: int, where: str) -> str:
    text = _text(cell)
    if not re.fullmatch(r"\d+", text):
        raise ExtractError(f"{where}: bad code {cell!r}")
    return text.zfill(width)


def parse_year(cell: Cell) -> tuple[int, str | None] | None:
    if isinstance(cell, int | float) and not isinstance(cell, bool):
        return (int(cell), None) if float(cell).is_integer() and 1800 <= cell <= 2011 else None
    match = _YEAR.match(_text(cell))
    if match is None:
        return None
    marker = (match["pre"] + match["post"]) or None
    return int(match["year"]), marker


def parse_value(cell: Cell, *, integral: bool, where: str) -> Parsed:
    """Parse one numeric cell. Placeholders come back as 'not-available'; callers decide
    when a placeholder means 'not-applicable' (no preceding census)."""
    raw = "" if cell is None else str(cell)
    if isinstance(cell, int | float) and not isinstance(cell, bool):
        number = float(cell)
        if integral and not number.is_integer():
            raise ExtractError(f"{where}: expected a whole number, got {cell!r}")
        return Parsed(number, "value", None, raw)
    text = _text(cell)
    if text == "" or _PLACEHOLDER.match(text) or _NOT_AVAILABLE.match(text):
        return Parsed(None, "not-available", None, raw)
    if _MARKER_ONLY.match(text):
        return Parsed(None, "not-available", text, raw)
    match = _NUMBER.match(text)
    if match is None:
        raise ExtractError(f"{where}: cannot read {cell!r}")
    if integral and match["fraction"]:
        raise ExtractError(f"{where}: expected a whole number, got {cell!r}")
    number = float(match["digits"].replace(",", "") + (match["fraction"] or ""))
    if match["sign"] == "-":
        number = -number
    return Parsed(number, "value", match["marker"] or None, raw)


def _find_anchor(rows: Sequence[Sequence[Cell]]) -> int:
    for index, row in enumerate(rows[:12]):
        if [_text(cell) for cell in row[:COLUMNS]] == [str(n) for n in range(1, COLUMNS + 1)]:
            return index
    raise ExtractError("no column-number row (1..9) in the first 12 rows")


def _check_header(rows: Sequence[Sequence[Cell]], anchor: int) -> None:
    for column, word in enumerate(_HEADER_WORDS):
        text = " ".join(_text(row[column]) for row in rows[1:anchor] if column < len(row)).lower()
        if word not in text:
            raise ExtractError(f"header of column {column + 1} lacks {word!r}: {text!r}")


def _is_data_row(row: Sequence[Cell]) -> bool:
    if parse_year(row[3]) is None:
        return False
    persons = row[4]
    if isinstance(persons, int | float) and not isinstance(persons, bool):
        return True
    text = _text(persons)
    return bool(
        _NOT_AVAILABLE.match(text)
        or _PLACEHOLDER.match(text)
        or _MARKER_ONLY.match(text)
        or _NUMBER.match(text)
    )


def extract_sheet(rows: Sequence[Sequence[Cell]], *, expected_state: str | None) -> SheetResult:
    """Parse one A-02 sheet. `expected_state` is the file's state code, or None for India."""
    padded = [list(row) + [""] * (COLUMNS - len(row)) for row in rows]
    anchor = _find_anchor(padded)
    _check_header(padded, anchor)
    data_rows = [i for i in range(anchor + 1, len(padded)) if _is_data_row(padded[i])]
    if not data_rows:
        raise ExtractError("no data rows")
    last = data_rows[-1]
    is_data = set(data_rows)
    result = SheetResult()

    # Rows are built after the scan because a wrapped name is only complete at the
    # end of its block, and every row of the block must carry the full name.
    blocks: list[dict[str, str]] = []
    current: int | None = None  # index into `blocks`
    pending: list[tuple[int, int, int, str | None, str | None]] = []
    for index in range(anchor + 1, last + 1):
        row = padded[index]
        where = f"row {index + 1}"
        if not any(_text(cell) for cell in row):
            current = None
            continue
        if index not in is_data:
            raise ExtractError(
                f"{where}: unexpected non-data row inside the table: {row[:COLUMNS]}"
            )
        extra = [_text(cell) for cell in row[COLUMNS:] if _text(cell)]
        if any(not _PLACEHOLDER.match(text) for text in extra):
            raise ExtractError(f"{where}: content beyond column {COLUMNS}: {extra}")
        if extra:
            result.warnings.append(f"{where}: ignored placeholder cells beyond column 9: {extra}")

        state_text, district_text, name_text = _text(row[0]), _text(row[1]), _text(row[2])
        row_marker: str | None = None
        if state_text or district_text:
            if state_text:
                state = _code(row[0], 2, where)
            elif expected_state is not None:
                state = expected_state
                result.warnings.append(f"{where}: no state code; used the file's code {state}")
            else:
                raise ExtractError(f"{where}: no state code")
            district = _code(row[1], 3, where)
            if expected_state is not None and state != expected_state:
                raise ExtractError(f"{where}: state code {state} in the file for {expected_state}")
            if expected_state is None and district != "000":
                raise ExtractError(f"{where}: district row {district} in the India file")
            if not name_text:
                raise ExtractError(f"{where}: area without a name")
            blocks.append({"state": state, "district": district, "name": name_text})
            current = len(blocks) - 1
        elif current is None:
            raise ExtractError(f"{where}: data row without an area")
        elif name_text and _MARKER_ONLY.match(name_text):
            row_marker = name_text
        elif name_text:
            blocks[current]["name"] += f" {name_text}"  # name wrapped onto this row

        parsed_year = parse_year(row[3])
        if parsed_year is None:  # cannot happen: _is_data_row checked it
            raise ExtractError(f"{where}: no census year")
        year, year_marker = parsed_year
        pending.append((index, current, year, year_marker, row_marker))

    previous: dict[int, int] = {}
    for index, block_id, year, year_marker, row_marker in pending:
        is_first = block_id not in previous
        if not is_first and year <= previous[block_id]:
            raise ExtractError(f"row {index + 1}: year {year} does not follow {previous[block_id]}")
        previous[block_id] = year
        row = padded[index]
        where = f"row {index + 1}"
        variation_abs = parse_value(row[5], integral=True, where=f"{where} col 6")
        variation_pct = parse_value(row[6], integral=False, where=f"{where} col 7")
        if is_first:
            for label, parsed in (("absolute", variation_abs), ("percentage", variation_pct)):
                if parsed.status == "value" and parsed.value == 0:
                    result.warnings.append(f"{where}: 0 as the first year's {label} variation")
                elif parsed.status == "value":
                    raise ExtractError(f"{where}: first census year has a {label} variation")
            variation_abs = Parsed(None, "not-applicable", None, variation_abs.raw)
            variation_pct = Parsed(None, "not-applicable", None, variation_pct.raw)
        owner = blocks[block_id]
        state, district = owner["state"], owner["district"]
        name_match = _NAME_MARKER.match(owner["name"])
        area_name = name_match["name"] if name_match else owner["name"]
        area_marker = name_match["marker"] if name_match else None
        level: Level = "india" if state == "00" else "state" if district == "000" else "district"
        result.rows.append(
            A02Row(
                sheet_row=index + 1,
                state_code=state,
                district_code=district,
                level=level,
                area_name=area_name,
                area_marker=area_marker,
                year=year,
                year_marker=year_marker,
                row_marker=row_marker,
                persons=parse_value(row[4], integral=True, where=f"{where} col 5"),
                variation_abs=variation_abs,
                variation_pct=variation_pct,
                males=parse_value(row[7], integral=True, where=f"{where} col 8"),
                females=parse_value(row[8], integral=True, where=f"{where} col 9"),
            )
        )

    for index in range(last + 1, len(padded)):
        text = " ".join(_text(cell) for cell in padded[index] if _text(cell) not in ("", "0"))
        if text:
            result.notes.append((index + 1, text))
    return result
