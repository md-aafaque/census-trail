"""Checks for the india-web bundle (V-WEB-*). The bundle is written only if all of them pass.

- V-WEB-1: every district and claim appears once; decoded shapes are valid; neighbours still
  share identical edges.
- V-WEB-2: decoded shapes keep their area (simplification and quantization stay small).
- V-WEB-3: every published observation decodes back exactly: value, status, class, years,
  flags, notes, method and denominator.
- V-WEB-4: units, notes, sources and cell locators are complete and agree with the dataset.
- V-WEB-5: files stay within the size budget.
- V-WEB-6: land border, claimed border and coast together make up India's whole outline; the
  Line of Control and Line of Actual Control are not empty.
- V-WEB-7: the overview (the explorer's first view) is the same coverage drawn coarser: every
  district and claim once, valid shapes, shared edges, areas close to the published ones, and an
  outline whose land border and coast add up.
- V-WEB-8: the land border and claimed border, as drawn, keep to the Survey of India's outline.
"""

import gzip
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import geopandas as gpd
import numpy as np
import numpy.typing as npt
import polars as pl
import shapely
from shapely.geometry.base import BaseGeometry

from popmap.bundles.india_web import COUNTS, GZIP_BUDGET_BYTES, OVERVIEW_GZIP_BUDGET_BYTES
from popmap.bundles.india_web.codec import decode_object, decode_values
from popmap.bundles.india_web.data import A02_COLUMNS, unit_order
from popmap.bundles.india_web.geometry import WEB, Geometry
from popmap.datasets.india_boundaries.build import EQUAL_AREA
from popmap.validation import (
    CheckResult,
    Explanation,
    Finding,
    Key,
    load_explanations,
    run_checks,
)

PACKAGE = "popmap.bundles.india_web"
FILE = "india-web"
MAX_AREA_CHANGE_PCT = 2.0  # per shape of 100 km² or more
MAX_AREA_CHANGE_KM2 = 2.0  # per shape under 100 km²
LINE_TOLERANCE = 0.005  # land border + coast must equal the outline's length within 0.5%
# The overview is drawn only at the opening zooms, where a device pixel covers 1.7 km or more.
# Measured on 2026-12-09: at most 6.7% (shapes of 100 km² or more) and 5.1 km² (smaller ones).
# These limits guard against a regression; they are not a licence to draw worse.
OVERVIEW_MAX_AREA_CHANGE_PCT = 8.0
OVERVIEW_MAX_AREA_CHANGE_KM2 = 8.0
BORDER_STEP_M = 1_000.0  # measure the drawn border against the official one this often
# Most of it lies within 1 km, and the rest within 3.3 km (measured 2026-12-24). The enclaves and
# side creeks that 0.5.1 drew as border were 4.1 to 12.2 km off.
MAX_BORDER_OFFSET_KM = 4.0
DETAIL_FILE = "geo.topo.json"
OVERVIEW_FILE = "geo-overview.topo.json"


@dataclass
class Bundle:
    geometry: Geometry
    units: list[dict[str, Any]]
    values: dict[str, dict[str, Any]]
    notes: dict[str, dict[str, Any]]
    sources: dict[str, Any]
    locators: dict[str, Any]
    files: dict[str, bytes]  # serialized outputs, by path inside the bundle
    observations: pl.DataFrame
    published_units: pl.DataFrame
    official: BaseGeometry  # the Survey of India's outline, EPSG:4326
    problems: list[str] = field(default_factory=list)


def _finding(check: str, area: str, measure: str, diff: float, detail: str) -> Finding:
    return Finding(check, FILE, area, measure, 0, diff, detail)


def _topology(b: "Bundle", name: str = DETAIL_FILE) -> dict[str, Any]:
    """A topology as written to disk, so the checks prove the serialized file."""
    parsed: dict[str, Any] = json.loads(b.files[name])
    return parsed


def _coverage_findings(
    result: CheckResult, ids: list[str], decoded: dict[str, BaseGeometry]
) -> None:
    """Every expected shape once, each valid, and neighbours sharing identical edges."""
    expected = set(ids)
    result.compared = len(expected)
    for uid in sorted(expected - set(decoded)):
        result.findings.append(_finding(result.check, uid, "missing", 0, "not in the topology"))
    for uid in sorted(set(decoded) - expected):
        result.findings.append(_finding(result.check, uid, "extra", 0, "unknown feature"))
    for uid, geom in decoded.items():
        if geom.is_empty or not geom.is_valid:
            reason = shapely.is_valid_reason(geom)
            result.findings.append(_finding(result.check, uid, "geometry", 0, reason))
    if not shapely.coverage_is_valid(np.asarray(list(decoded.values()), dtype=object)):
        result.findings.append(
            _finding(result.check, "*", "coverage", 0, "decoded neighbours do not share edges")
        )


def check_geometry(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-1", "Every district and claim once; valid shapes; shared edges")
    for problem in b.problems + b.geometry.problems:
        result.findings.append(_finding(result.check, "*", "build", 0, problem))
    _coverage_findings(result, b.geometry.ids, decode_object(_topology(b), "units"))
    result.notes.append(
        f"{len(b.geometry.detail.topology['arcs'])} arcs; cleaning moved "
        f"{len(b.geometry.repairs)} shapes by at least 0.001 km²"
    )
    for repair in b.geometry.repairs:
        result.notes.append(
            f"cleaning: {repair['id']} {repair['km2_before']:,.3f} → {repair['km2_after']:,.3f} "
            f"km² (moved {repair['moved_km2']} km²)"
        )
    return result


def _area_findings(
    result: CheckResult,
    b: Bundle,
    decoded: dict[str, BaseGeometry],
    max_pct: float,
    max_km2: float,
) -> None:
    """Each decoded shape's area against the published shape's (equal-area projection)."""
    ids = b.geometry.ids
    before = gpd.GeoSeries(b.geometry.published, crs=WEB).to_crs(EQUAL_AREA).area / 1e6
    after = gpd.GeoSeries([decoded[i] for i in ids], crs="EPSG:4326").to_crs(EQUAL_AREA).area
    after = after / 1e6
    changes = []
    for uid, old, new in zip(ids, before, after, strict=True):
        diff = new - old
        pct = 100 * diff / old
        changes.append((abs(pct), uid, old, new))
        too_big = abs(pct) > max_pct if old >= 100 else abs(diff) > max_km2
        if too_big:
            result.findings.append(
                _finding(result.check, uid, "area", round(diff, 3), f"{old:,.2f} → {new:,.2f} km²")
            )
    pcts = sorted(c[0] for c in changes)
    result.notes.append(
        f"area change: median {pcts[len(pcts) // 2]:.3f}%, max {pcts[-1]:.3f}%, "
        f"over 0.5%: {sum(p > 0.5 for p in pcts)}"
    )
    for pct, uid, old, new in sorted(changes, reverse=True)[:5]:
        result.notes.append(f"{uid}: {old:,.2f} → {new:,.2f} km² ({pct:.2f}%)")


def check_shapes(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-2", "Decoded shapes keep their published area")
    decoded = decode_object(_topology(b), "units")
    result.compared = len(b.geometry.ids)
    _area_findings(result, b, decoded, MAX_AREA_CHANGE_PCT, MAX_AREA_CHANGE_KM2)
    return result


def _resolved_basis(
    var: str,
    record: dict[str, Any],
    unit_id: str,
    area: dict[str, float],
    decoded: dict[str, dict[tuple[str, int], dict[str, Any]]],
    persons_by_year: dict[tuple[str, int], Any],
    rule: str | None,
) -> Any:
    if record["basis"] != "rule":
        return record["basis"]
    if rule == "unit-area":
        return area[unit_id]
    if rule == "males":
        rnd = record["round"]
        males = decoded["pop.males"].get((unit_id, rnd))
        return None if males is None else males["value"]
    if rule == "persons-at-base-year":
        return persons_by_year.get((unit_id, record["base_year"]))
    return None


def check_values(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-3", "Every published observation decodes back exactly")
    order = [u["id"] for u in b.units]
    area = {u["id"]: u["areaKm2"] for u in b.units}
    docs = {var: json.loads(b.files[f"values/{var}.json"]) for var in b.values}
    decoded = {var: decode_values(doc, order) for var, doc in docs.items()}
    persons_by_year = {
        (uid, rec["year"]): rec["value"] for (uid, _), rec in decoded["pop.persons"].items()
    }
    seen: set[tuple[str, str, int]] = set()
    fields = ("value", "status", "value_class", "year", "base_year", "method_id", "derived")
    for row in b.observations.iter_rows(named=True):
        result.compared += 1
        var, uid, rnd = row["var_id"], row["unit_id"], row["census_round"]
        record = decoded.get(var, {}).get((uid, rnd))
        where = f"{uid}/{var}/{rnd}"
        if record is None:
            result.findings.append(_finding(result.check, where, "missing", 0, "not decoded"))
            continue
        seen.add((var, uid, rnd))
        record = {**record, "round": rnd}
        for name in fields:
            if record[name] != row[name]:
                result.findings.append(
                    _finding(result.check, where, name, 0, f"{record[name]!r} != {row[name]!r}")
                )
        if list(record["flags"]) != list(row["flags"]):
            result.findings.append(_finding(result.check, where, "flags", 0, "flags differ"))
        if list(record["note_ids"]) != list(row["note_ids"]):
            result.findings.append(_finding(result.check, where, "note_ids", 0, "notes differ"))
        rule = docs[var]["basisRule"]
        basis = _resolved_basis(var, record, uid, area, decoded, persons_by_year, rule)
        if basis != row["basis_value"]:
            result.findings.append(
                _finding(result.check, where, "basis", 0, f"{basis!r} != {row['basis_value']!r}")
            )
    for var, records in decoded.items():
        for uid, rnd in records:
            if (var, uid, rnd) not in seen:
                result.findings.append(
                    _finding(result.check, f"{uid}/{var}/{rnd}", "extra", 0, "not in the dataset")
                )
    return result


def check_references(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-4", "Units, notes, sources and cell locators are consistent")
    published = {r["unit_id"]: r for r in b.published_units.iter_rows(named=True)}
    if [u["id"] for u in b.units] != unit_order(b.published_units):
        result.findings.append(_finding(result.check, "*", "units", 0, "unit list differs"))
    # The census's own 2011 densities, carried for the explorer's cross-check, must agree with
    # ours to the census's rounding (V-DENSITY-1's tolerance for whole numbers).
    density = decode_values(b.values["density.persons_per_km2"], [u["id"] for u in b.units])
    for u in b.units:
        printed = u.get("densityPublished")
        if printed is None:
            continue
        ours = density.get((u["id"], 2011), {}).get("value")
        if ours is None or abs(ours - printed) > 0.5:
            result.findings.append(
                _finding(result.check, u["id"], "density", 0, f"ours {ours}, printed {printed}")
            )
    pairs = {
        "name": "name",
        "level": "level",
        "parent": "parent_id",
        "areaKm2": "area_km2",
        "areaKm2Published": "area_km2_published",
        "areaRow": "area_source_row",
    }
    for unit in b.units:
        result.compared += 1
        row = published.get(unit["id"])
        if row is None:
            result.findings.append(_finding(result.check, unit["id"], "unit", 0, "unknown unit"))
            continue
        for ours, theirs in pairs.items():
            if unit[ours] != row[theirs]:
                result.findings.append(_finding(result.check, unit["id"], ours, 0, "differs"))
        if unit["notes"] != list(row["note_ids"]):
            result.findings.append(_finding(result.check, unit["id"], "notes", 0, "differs"))
        if unit["level"] != "country" and "label" not in unit:
            result.findings.append(_finding(result.check, unit["id"], "label", 0, "no label"))

    referenced = {n for u in b.units for n in u["notes"]}
    for doc in b.values.values():
        for block in doc["byRound"].values():
            referenced |= {n for ids in block.get("notes", {}).values() for n in ids}
    for note in sorted(referenced - set(b.notes)):
        result.findings.append(_finding(result.check, note, "note", 0, "referenced, not bundled"))

    a02 = b.sources["census-in-a02"]["files"]
    order = [u["id"] for u in b.units]
    index = {uid: str(i) for i, uid in enumerate(order)}
    counts = b.observations.filter(
        pl.col("var_id").is_in(COUNTS) & pl.col("source_row").is_not_null()
    )
    for row in counts.iter_rows(named=True):
        where = f"{row['unit_id']}/{row['var_id']}/{row['census_round']}"
        record = a02.get(row["source_file"])
        if record is None or record["sha256"] != row["source_file_sha256"]:
            result.findings.append(_finding(result.check, where, "source", 0, "file not bundled"))
        locator = b.locators["census-in-a02"].get(index[row["unit_id"]])
        if (
            locator is None
            or locator["file"] != row["source_file"]
            or locator["rows"].get(str(row["census_round"])) != row["source_row"]
        ):
            result.findings.append(_finding(result.check, where, "locator", 0, "row differs"))
        if row["source_column"] not in A02_COLUMNS[row["var_id"]].lower():
            result.findings.append(_finding(result.check, where, "column", 0, "column differs"))
    if len(b.sources["census-in-a01"]["files"]) != 1:
        result.findings.append(_finding(result.check, "census-in-a01", "files", 0, "not one"))
    return result


def check_sizes(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-5", "Files stay within the size budget")
    budgets = {DETAIL_FILE: GZIP_BUDGET_BYTES, OVERVIEW_FILE: OVERVIEW_GZIP_BUDGET_BYTES}
    for name, data in sorted(b.files.items()):
        result.compared += 1
        packed = len(gzip.compress(data, 9, mtime=0))
        result.notes.append(f"{name}: {len(data):,} bytes, {packed:,} gzipped")
        budget = budgets.get(name)
        if budget is not None and packed > budget:
            result.findings.append(
                _finding(result.check, name, "gzip", packed - budget, "over budget")
            )
    return result


def _line_findings(result: CheckResult, topology: dict[str, Any]) -> None:
    """Land border and coast must together make up the outline of the encoded units."""
    lines = decode_object(topology, "lines")
    units = decode_object(topology, "units")
    outline = shapely.coverage_union_all(np.asarray(list(units.values()), dtype=object))

    def km(geom: shapely.Geometry) -> float:
        length: float = gpd.GeoSeries([geom], crs="EPSG:4326").to_crs(EQUAL_AREA).length.iloc[0]
        return length / 1000

    total = km(outline.boundary)
    land, coast, claimed = (km(lines[k]) for k in ("landBorder", "coast", "claimedBorder"))
    loc, lac = km(lines["loc"]), km(lines["lac"])
    result.compared = 5
    result.notes.append(
        f"outline {total:,.0f} km = land border {land:,.0f} km + claimed border {claimed:,.0f} km"
        f" + coast {coast:,.0f} km ({100 * (land + claimed + coast - total) / total:+.2f}%)"
    )
    result.notes.append(f"Line of Control {loc:,.0f} km; Line of Actual Control {lac:,.0f} km")
    if abs(land + claimed + coast - total) > LINE_TOLERANCE * total:
        result.findings.append(
            _finding(
                result.check, "*", "length", round(land + claimed + coast - total, 1), "mismatch"
            )
        )
    for name, length in (
        ("landBorder", land),
        ("coast", coast),
        ("claimedBorder", claimed),
        ("loc", loc),
        ("lac", lac),
    ):
        if length <= 0:
            result.findings.append(_finding(result.check, name, "length", 0, "empty"))


def check_lines(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-6", "Land border and coast together make up the outline")
    _line_findings(result, _topology(b))
    return result


def check_overview(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-7", "The overview is the same coverage, drawn coarser")
    topology = _topology(b, OVERVIEW_FILE)
    decoded = decode_object(topology, "units")
    _coverage_findings(result, b.geometry.ids, decoded)
    if not result.findings:
        _area_findings(
            result, b, decoded, OVERVIEW_MAX_AREA_CHANGE_PCT, OVERVIEW_MAX_AREA_CHANGE_KM2
        )
        _line_findings(result, topology)
    points = sum(len(arc) for arc in topology["arcs"])
    detail = sum(len(arc) for arc in _topology(b)["arcs"])
    result.notes.append(f"{points:,} arc points, against {detail:,} in the detail")
    return result


def border_offsets(
    line: BaseGeometry, official: BaseGeometry
) -> tuple[npt.NDArray[np.object_], npt.NDArray[np.float64]]:
    """Points along a line, and each one's distance to the official outline (metres in and out)."""
    points = np.concatenate(
        [
            shapely.line_interpolate_point(part, np.arange(0, part.length, BORDER_STEP_M))
            for part in shapely.get_parts(line)
        ]
    )
    xy, ring = shapely.get_coordinates(
        shapely.get_rings(shapely.get_parts(official)), return_index=True
    )
    steps = np.stack([xy[:-1], xy[1:]], axis=1)[ring[:-1] == ring[1:]]
    _, metres = shapely.STRtree(shapely.linestrings(steps)).query_nearest(
        points, all_matches=False, return_distance=True
    )
    return points, metres


def check_official_border(b: Bundle) -> CheckResult:
    result = CheckResult("V-WEB-8", "The drawn border keeps to the Survey of India's outline")
    official = gpd.GeoSeries([b.official], crs="EPSG:4326").to_crs(EQUAL_AREA).iloc[0]
    for name in (DETAIL_FILE, OVERVIEW_FILE):
        lines = decode_object(_topology(b, name), "lines")
        for key in ("landBorder", "claimedBorder"):
            line = gpd.GeoSeries([lines[key]], crs="EPSG:4326").to_crs(EQUAL_AREA).iloc[0]
            points, metres = border_offsets(line, official)
            result.compared += len(points)
            km = metres / 1000
            worst = int(km.argmax())
            place = gpd.GeoSeries([points[worst]], crs=EQUAL_AREA).to_crs("EPSG:4326").iloc[0]
            where = f"{shapely.get_y(place):.2f}°N {shapely.get_x(place):.2f}°E"
            result.notes.append(
                f"{name} {key}: median {np.median(km):.2f} km from it, 95% within "
                f"{np.percentile(km, 95):.2f} km, most {km[worst]:.2f} km at {where}"
            )
            if km[worst] > MAX_BORDER_OFFSET_KM:
                result.findings.append(
                    _finding(
                        result.check, key, "offset", round(float(km[worst]), 2), f"{name}: {where}"
                    )
                )
    return result


def validate(b: Bundle, explanations: dict[Key, Explanation] | None = None) -> dict[str, Any]:
    checks: list[Callable[[Bundle], CheckResult]] = [
        check_geometry,
        check_shapes,
        check_values,
        check_references,
        check_sizes,
        check_lines,
        check_overview,
        check_official_border,
    ]
    known = load_explanations(PACKAGE) if explanations is None else explanations
    return run_checks(b, checks, known)
