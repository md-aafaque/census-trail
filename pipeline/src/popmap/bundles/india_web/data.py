"""The data half of the web bundle: units, values, notes, sources and cell locators.

Values are columnar: for each variable and census round, one array aligned with the unit order
in units.json, plus sparse exceptions for everything that is not the round's default (status,
value class, actual census year, base year, flags, notes, method, denominator). A check decodes
all of it back and compares it with the published observations, so nothing is lost or changed.
"""

from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import polars as pl

from popmap.bundles.india_web import COUNTS, ROUNDS, VARIABLES
from popmap.manifest import load_manifest
from popmap.sources import census_in_a01, census_in_a02, datameet_in_maps, natural_earth
from popmap.sources.census_in_a02.catalog import load_catalog

LEVEL_RANK = {"country": 0, "state": 1, "district": 2}
ABSENT = "absent"  # the dataset has no row for this unit, variable and round

# How each derived variable's denominator (basis_value) follows from other values. Rows where
# it does not are listed as exceptions; the round-trip check proves the rules.
BASIS_RULE = {
    "density.persons_per_km2": "unit-area",
    "sex_ratio.females_per_1000_males": "males",
    "growth.pct": "persons-at-base-year",
    "growth.annual_pct": "persons-at-base-year",
}

A02_TITLE = "Table A-2: Decadal variation in population since 1901"
A01_TITLE = "Table A-1: Number of villages, towns, households, population and area"
PUBLISHER = "Office of the Registrar General & Census Commissioner, India"
CENSUS_LICENCE = "Not yet confirmed with the census office"
A02_COLUMNS = {  # the extractor checks these header words in every A-02 file
    "pop.persons": "column 5, “Persons”",
    "pop.males": "column 8, “Males”",
    "pop.females": "column 9, “Females”",
}
A01_AREA_COLUMN = "“Area (In sq. km)”"  # read from the raw file, 2026-12-06


def unit_order(units: pl.DataFrame) -> list[str]:
    """India, then states by code, then districts by code."""
    rows = sorted(
        units.iter_rows(named=True),
        key=lambda r: (LEVEL_RANK[r["level"]], r["state_code"], r["district_code"]),
    )
    return [r["unit_id"] for r in rows]


def build_units(
    units: pl.DataFrame,
    order: list[str],
    shapes: dict[str, tuple[float, float]],
    labels: dict[str, tuple[float, float]],
    published: dict[str, float] | None = None,
    alt_names: dict[str, list[str]] | None = None,
) -> list[dict[str, Any]]:
    """`shapes` maps district IDs to (polygon km², deviation %); `labels` maps IDs to lon/lat.

    `published` maps unit IDs to the 2011 density the census prints in Table A-1, for the
    explorer's cross-check; `alt_names` to other spellings of the name, for search.
    """
    by_id = {r["unit_id"]: r for r in units.iter_rows(named=True)}
    out = []
    for uid in order:
        r = by_id[uid]
        item: dict[str, Any] = {
            "id": uid,
            "level": r["level"],
            "name": r["name"],
            "parent": r["parent_id"],
            "stateCode": r["state_code"],
            "areaKm2": r["area_km2"],
            "areaKm2Published": r["area_km2_published"],
            "areaRow": r["area_source_row"],
            "notes": list(r["note_ids"]),
        }
        if r["level"] == "district":
            item["districtCode"] = r["district_code"]
            polygon_km2, deviation = shapes[uid]
            item["shapeKm2"] = polygon_km2
            item["shapeDeviationPct"] = deviation
        if uid in labels:
            lon, lat = labels[uid]
            item["label"] = [round(lon, 4), round(lat, 4)]
        if published and uid in published:
            item["densityPublished"] = published[uid]
        if alt_names and alt_names.get(uid):
            item["altNames"] = alt_names[uid]
        out.append(item)
    return out


def published_densities(a01: pl.DataFrame, units: pl.DataFrame) -> dict[str, float]:
    """The 2011 density Table A-1 prints for India, each state and each district (total rows)."""
    level = {"india": "country", "state": "state", "district": "district"}
    rows = a01.filter(
        (pl.col("tru") == "total")
        & pl.col("level").is_in(list(level))
        & (pl.col("density_status") == "value")
    )
    printed = {
        (
            level[r["level"]],
            r["state_code"],
            r["district_code"] if r["level"] == "district" else None,
        ): r["density"]
        for r in rows.iter_rows(named=True)
    }
    out: dict[str, float] = {}
    for u in units.iter_rows(named=True):
        state = "00" if u["level"] == "country" else u["state_code"]
        key = (u["level"], state, u["district_code"] if u["level"] == "district" else None)
        if key in printed:
            out[u["unit_id"]] = _number(printed[key], True)
    return out


def _number(value: float, integral: bool) -> int | float:
    return int(value) if integral and float(value).is_integer() else value


def _most_common(values: Iterable[Any]) -> Any:
    counts = Counter(values)
    best = max(counts.values())
    return sorted((v for v, n in counts.items() if n == best), key=str)[0]


def _expected_basis(
    var: str,
    row: dict[str, Any],
    area: dict[str, float],
    males: dict[tuple[str, int], float | None],
    persons_by_year: dict[tuple[str, int], float | None],
) -> float | None:
    rule = BASIS_RULE.get(var)
    if rule == "unit-area":
        return area[row["unit_id"]]
    if rule == "males":
        return males.get((row["unit_id"], row["census_round"]))
    if rule == "persons-at-base-year" and row["base_year"] is not None:
        return persons_by_year.get((row["unit_id"], row["base_year"]))
    return None


def build_values(
    obs: pl.DataFrame, units: pl.DataFrame, order: list[str]
) -> dict[str, dict[str, Any]]:
    index = {uid: i for i, uid in enumerate(order)}
    area = dict(zip(units["unit_id"], units["area_km2"], strict=True))
    males = {
        (u, r): v
        for u, r, v in obs.filter(pl.col("var_id") == "pop.males")
        .select("unit_id", "census_round", "value")
        .iter_rows()
    }
    persons_by_year = {
        (u, y): v
        for u, y, v in obs.filter(pl.col("var_id") == "pop.persons")
        .select("unit_id", "year", "value")
        .iter_rows()
    }
    docs: dict[str, dict[str, Any]] = {}
    for var in VARIABLES:
        rows_v = obs.filter(pl.col("var_id") == var)
        if rows_v.is_empty():
            continue
        derived = set(rows_v["derived"].to_list())
        if len(derived) != 1:
            raise ValueError(f"{var}: derived flag is not constant")
        method = _most_common(rows_v["method_id"].to_list())
        has_base = bool(rows_v["base_year"].is_not_null().any())
        by_round: dict[str, Any] = {}
        for rnd in ROUNDS:
            rows = {
                r["unit_id"]: r
                for r in rows_v.filter(pl.col("census_round") == rnd).iter_rows(named=True)
            }
            if not rows:
                continue  # e.g. growth in 1901: a round missing from byRound has no rows at all
            values: list[int | float | None] = []
            klass = _most_common(r["value_class"] for r in rows.values())
            doc: dict[str, Any] = {"class": klass}
            exceptions: dict[str, dict[str, Any]] = {
                k: {}
                for k in ("status", "classX", "year", "base", "flags", "notes", "method", "basis")
            }
            for uid in order:
                i = str(index[uid])
                row = rows.get(uid)
                if row is None:
                    values.append(None)
                    exceptions["status"][i] = ABSENT
                    continue
                values.append(
                    None if row["value"] is None else _number(row["value"], var in COUNTS)
                )
                if row["status"] != "value":
                    exceptions["status"][i] = row["status"]
                if row["value_class"] != klass:
                    exceptions["classX"][i] = row["value_class"]
                if row["year"] != rnd:
                    exceptions["year"][i] = row["year"]
                if row["base_year"] != (rnd - 10 if has_base else None):
                    exceptions["base"][i] = row["base_year"]
                if row["flags"]:
                    exceptions["flags"][i] = list(row["flags"])
                if row["note_ids"]:
                    exceptions["notes"][i] = list(row["note_ids"])
                if row["method_id"] != method:
                    exceptions["method"][i] = row["method_id"]
                expected = _expected_basis(var, row, area, males, persons_by_year)
                if row["basis_value"] != expected:
                    exceptions["basis"][i] = row["basis_value"]
            doc["v"] = values
            doc.update({k: v for k, v in exceptions.items() if v})
            by_round[str(rnd)] = doc
        docs[var] = {
            "var": var,
            "derived": derived.pop(),
            "method": method,
            "hasBase": has_base,
            "basisRule": BASIS_RULE.get(var),
            "rounds": [int(r) for r in by_round],
            "byRound": by_round,
        }
    return docs


def build_notes(notes: pl.DataFrame) -> dict[str, dict[str, Any]]:
    return {
        r["note_id"]: {
            "source": r["source_id"],
            "file": r["file_key"],
            "marker": r["marker"],
            "text": r["text"],
            "summary": r["summary"],
        }
        for r in notes.sort("note_id").iter_rows(named=True)
    }


def build_locators(obs: pl.DataFrame, order: list[str]) -> tuple[dict[str, Any], list[str]]:
    """Where each count sits in its A-2 file: one file per unit, one sheet row per round."""
    problems: list[str] = []
    index = {uid: i for i, uid in enumerate(order)}
    counts = obs.filter(pl.col("var_id").is_in(COUNTS) & pl.col("source_row").is_not_null())
    out: dict[str, dict[str, Any]] = {}
    for (uid,), group in counts.group_by(["unit_id"], maintain_order=True):
        files = set(group["source_file"].to_list())
        if len(files) != 1:
            problems.append(f"{uid}: counts come from {len(files)} files")
            continue
        rows: dict[str, int] = {}
        for rnd, var, row in group.select("census_round", "var_id", "source_row").iter_rows():
            if str(rnd) in rows and rows[str(rnd)] != row:
                problems.append(f"{uid} {rnd}: {var} is on row {row}, not {rows[str(rnd)]}")
            rows.setdefault(str(rnd), row)
        out[str(index[str(uid)])] = {"file": files.pop(), "rows": dict(sorted(rows.items()))}
    return dict(sorted(out.items(), key=lambda kv: int(kv[0]))), problems


def _file_record(raw: Path, source_id: str, keys: set[str] | None) -> dict[str, Any]:
    manifest = load_manifest(raw / source_id, source_id)
    records = {}
    for f in manifest.files:
        if keys is not None and f.key not in keys:
            continue
        records[f.key] = {
            "name": f.original_name,
            "sha256": f.sha256,
            "officialUrl": f.official_url,
            "archiveUrl": f.archive_url,
            "route": f.retrieval_route,
            "retrievedAt": f.retrieved_at.date().isoformat(),
        }
    return records


def build_sources(raw: Path, obs: pl.DataFrame) -> dict[str, Any]:
    used = set(obs.filter(pl.col("source_file").is_not_null())["source_file"].to_list())
    a02_files = _file_record(raw, census_in_a02.SOURCE_ID, used)
    areas = {entry.code: entry.area for entry in load_catalog().entries}
    for key, record in a02_files.items():
        record["area"] = areas[key.split("/", 1)[0]]
    return {
        census_in_a02.SOURCE_ID: {
            "census": "Census of India 2011",
            "title": A02_TITLE,
            "publisher": PUBLISHER,
            "licence": CENSUS_LICENCE,
            "columns": A02_COLUMNS,
            "files": a02_files,
        },
        census_in_a01.SOURCE_ID: {
            "census": "Census of India 2011",
            "title": A01_TITLE,
            "publisher": PUBLISHER,
            "licence": CENSUS_LICENCE,
            "columns": {"area": A01_AREA_COLUMN},
            "files": _file_record(raw, census_in_a01.SOURCE_ID, None),
        },
        datameet_in_maps.SOURCE_ID: {
            "title": "DataMeet India maps: Census 2011 districts",
            "publisher": "DataMeet India community",
            "licence": "CC BY 2.5 India",
        },
        natural_earth.SOURCE_ID: {
            "title": f"Natural Earth 1:10m land, version {natural_earth.VERSION}",
            "publisher": "Natural Earth",
            "licence": "Public domain",
            "use": "Only to tell India's land border from its coast on the map",
        },
    }
