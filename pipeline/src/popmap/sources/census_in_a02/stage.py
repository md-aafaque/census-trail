"""Extract every A-02 spreadsheet recorded in the raw manifest into one staged table.

Outputs (in staged/census-in-a02/):
- rows.parquet: one row per area and census year, every value with its status, marker and
  the raw cell text, plus the file, sheet and row it came from.
- notes.json: the notes printed under each table, verbatim, and the extractor's warnings.
- summary.json: input checksums and row counts, so a staged build can be traced to its inputs.
"""

import json
from pathlib import Path
from typing import Any

import polars as pl
from python_calamine import CalamineWorkbook

from popmap import __version__
from popmap.hashing import sha256_file
from popmap.manifest import load_manifest
from popmap.sources.census_in_a02.catalog import SOURCE_ID
from popmap.sources.census_in_a02.extract import A02Row, ExtractError, Parsed, extract_sheet

DECADAL_ROUNDS = frozenset(range(1901, 2012, 10))
# Territories whose early censuses were not held in India's decadal rounds. India's totals
# use these figures for the nearest round: Goa, Daman & Diu and Dadra & Nagar Haveli
# (Portuguese censuses of 1900-1960, Dadra & Nagar Haveli 1962) and Puducherry (French
# census of 1948 instead of 1951). Verified by exact arithmetic: with this mapping the
# states add up to India for every round and measure (check V-AGG-2).
OFF_ROUND_YEARS: dict[tuple[str, int], int] = {
    **{(code, year): year + 1 for code in ("25", "26", "30") for year in (1900, 1910, 1940, 1950)},
    ("25", 1960): 1961,
    ("30", 1960): 1961,
    ("26", 1962): 1961,
    ("34", 1948): 1951,
}

MEASURES = ("persons", "variation_abs", "variation_pct", "males", "females")
_COUNT_MEASURES = frozenset({"persons", "variation_abs", "males", "females"})

SCHEMA: dict[str, Any] = {
    "file_key": pl.String,
    "file_sha256": pl.String,
    "sheet": pl.String,
    "sheet_row": pl.Int32,
    "state_code": pl.String,
    "district_code": pl.String,
    "level": pl.String,
    "area_name": pl.String,
    "area_marker": pl.String,
    "year": pl.Int16,
    "census_round": pl.Int16,
    "year_marker": pl.String,
    "row_marker": pl.String,
}
for _measure in MEASURES:
    SCHEMA[_measure] = pl.Int64 if _measure in _COUNT_MEASURES else pl.Float64
    SCHEMA[f"{_measure}_status"] = pl.String
    SCHEMA[f"{_measure}_marker"] = pl.String
    SCHEMA[f"{_measure}_raw"] = pl.String


class StageError(RuntimeError):
    """The raw inputs are missing, changed or cannot be extracted."""


def census_round(state_code: str, year: int) -> int:
    """The national decadal round a census year belongs to (see OFF_ROUND_YEARS)."""
    if year in DECADAL_ROUNDS:
        return year
    try:
        return OFF_ROUND_YEARS[(state_code, year)]
    except KeyError:
        raise StageError(f"state {state_code}: census year {year} is not a known round") from None


def _record(row: A02Row, file_key: str, sha256: str, sheet: str) -> dict[str, object]:
    out: dict[str, object] = {
        "file_key": file_key,
        "file_sha256": sha256,
        "sheet": sheet,
        "sheet_row": row.sheet_row,
        "state_code": row.state_code,
        "district_code": row.district_code,
        "level": row.level,
        "area_name": row.area_name,
        "area_marker": row.area_marker,
        "year": row.year,
        "census_round": census_round(row.state_code, row.year),
        "year_marker": row.year_marker,
        "row_marker": row.row_marker,
    }
    for measure in MEASURES:
        parsed: Parsed = getattr(row, measure)
        value = parsed.value
        out[measure] = int(value) if value is not None and measure in _COUNT_MEASURES else value
        out[f"{measure}_status"] = parsed.status
        out[f"{measure}_marker"] = parsed.marker
        out[f"{measure}_raw"] = parsed.raw
    return out


def _write_json(path: Path, payload: object) -> None:
    temporary = path.with_name(f"{path.name}.tmp")
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def stage(raw_folder: Path, staged_folder: Path) -> dict[str, object]:
    manifest = load_manifest(raw_folder, SOURCE_ID)
    sheets = [record for record in manifest.files if record.key.endswith("/spreadsheet")]
    if not sheets:
        raise StageError(f"no spreadsheets recorded in {raw_folder}; run fetch first")

    records: list[dict[str, object]] = []
    notes: dict[str, object] = {}
    inputs: list[dict[str, str]] = []
    warning_count = 0
    for record in sheets:
        path = raw_folder / record.path
        if not path.is_file() or sha256_file(path) != record.sha256:
            raise StageError(f"{record.key}: {path} is missing or differs from the manifest")
        workbook = CalamineWorkbook.from_path(str(path))
        if len(workbook.sheet_names) != 1:
            raise StageError(f"{record.key}: expected one sheet, found {workbook.sheet_names}")
        sheet = workbook.sheet_names[0]
        cells = workbook.get_sheet_by_index(0).to_python(skip_empty_area=False)
        code = record.key.split("/", 1)[0]
        try:
            result = extract_sheet(cells, expected_state=None if code == "00" else code)
        except ExtractError as exc:
            raise StageError(f"{record.key} ({record.path}): {exc}") from exc
        records.extend(_record(row, record.key, record.sha256, sheet) for row in result.rows)
        notes[record.key] = {
            "path": record.path,
            "notes": [{"sheet_row": number, "text": text} for number, text in result.notes],
            "warnings": result.warnings,
        }
        warning_count += len(result.warnings)
        inputs.append({"key": record.key, "path": record.path, "sha256": record.sha256})

    frame = pl.DataFrame(records, schema=SCHEMA, orient="row").sort(
        ["file_key", "state_code", "district_code", "year"]
    )
    staged_folder.mkdir(parents=True, exist_ok=True)
    temporary = staged_folder / "rows.parquet.tmp"
    frame.write_parquet(temporary)
    temporary.replace(staged_folder / "rows.parquet")
    _write_json(staged_folder / "notes.json", notes)
    summary: dict[str, object] = {
        "source_id": SOURCE_ID,
        "popmap_version": __version__,
        "inputs": inputs,
        "rows": frame.height,
        "rows_by_level": dict(sorted(frame["level"].value_counts().iter_rows())),
        "areas": frame.select("state_code", "district_code").unique().height,
        "warnings": warning_count,
    }
    _write_json(staged_folder / "summary.json", summary)
    return summary
