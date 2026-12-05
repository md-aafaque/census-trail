"""Extract the A-1 workbook recorded in the raw manifest into a staged table.

Outputs (in staged/census-in-a01/): rows.parquet (one row per area and Total/Rural/Urban,
each value traceable to its sheet row), notes.json (the table's notes, verbatim) and
summary.json (input checksum and counts).
"""

from pathlib import Path
from typing import Any

import polars as pl
from python_calamine import CalamineWorkbook

from popmap import __version__
from popmap.hashing import sha256_file
from popmap.manifest import load_manifest
from popmap.sources.census_in_a01 import FILE_KEY, SOURCE_ID
from popmap.sources.census_in_a01.extract import COUNT_COLUMNS, ExtractError, extract_sheet
from popmap.staging import StageError, write_json, write_parquet

SHEET = "Sheet1"

SCHEMA: dict[str, Any] = {
    "file_key": pl.String,
    "file_sha256": pl.String,
    "sheet": pl.String,
    "sheet_row": pl.Int32,
    "state_code": pl.String,
    "district_code": pl.String,
    "subdistrict_code": pl.String,
    "level": pl.String,
    "area_name": pl.String,
    "area_marker": pl.String,
    "tru": pl.String,
    **dict.fromkeys(COUNT_COLUMNS, pl.Int64),
    "area_km2": pl.Float64,
    "area_km2_status": pl.String,
    "area_km2_raw": pl.String,
    "density": pl.Float64,
    "density_status": pl.String,
    "density_raw": pl.String,
}


def stage(raw_folder: Path, staged_folder: Path) -> dict[str, object]:
    record = load_manifest(raw_folder, SOURCE_ID).get(FILE_KEY)
    if record is None:
        raise StageError(f"{FILE_KEY} is not recorded in {raw_folder}; run fetch first")
    path = raw_folder / record.path
    if not path.is_file() or sha256_file(path) != record.sha256:
        raise StageError(f"{path} is missing or differs from the manifest")
    workbook = CalamineWorkbook.from_path(str(path))
    if SHEET not in workbook.sheet_names:
        raise StageError(f"no sheet {SHEET!r}; sheets are {workbook.sheet_names}")
    for other in workbook.sheet_names:
        if other != SHEET and workbook.get_sheet_by_name(other).to_python():
            raise StageError(f"sheet {other!r} is not empty; the layout has changed")
    cells = workbook.get_sheet_by_name(SHEET).to_python(skip_empty_area=False)
    try:
        result = extract_sheet(cells)
    except ExtractError as exc:
        raise StageError(f"{record.path}: {exc}") from exc

    records = [
        {
            "file_key": FILE_KEY,
            "file_sha256": record.sha256,
            "sheet": SHEET,
            "sheet_row": row.sheet_row,
            "state_code": row.state_code,
            "district_code": row.district_code,
            "subdistrict_code": row.subdistrict_code,
            "level": row.level,
            "area_name": row.area_name,
            "area_marker": row.area_marker,
            "tru": row.tru,
            **row.counts,
            "area_km2": row.area_km2.value,
            "area_km2_status": row.area_km2.status,
            "area_km2_raw": row.area_km2.raw,
            "density": row.density.value,
            "density_status": row.density.status,
            "density_raw": row.density.raw,
        }
        for row in result.rows
    ]
    frame = pl.DataFrame(records, schema=SCHEMA, orient="row").sort(
        ["state_code", "district_code", "subdistrict_code", "tru"]
    )
    staged_folder.mkdir(parents=True, exist_ok=True)
    write_parquet(frame, staged_folder / "rows.parquet")
    write_json(
        staged_folder / "notes.json",
        {
            FILE_KEY: {
                "path": record.path,
                "notes": [{"sheet_row": n, "text": t} for n, t in result.notes],
            }
        },
    )
    summary: dict[str, object] = {
        "source_id": SOURCE_ID,
        "popmap_version": __version__,
        "inputs": [{"key": FILE_KEY, "path": record.path, "sha256": record.sha256}],
        "rows": frame.height,
        "rows_by_level": dict(sorted(frame["level"].value_counts().iter_rows())),
        "areas": frame.select("state_code", "district_code", "subdistrict_code").unique().height,
    }
    write_json(staged_folder / "summary.json", summary)
    return summary
