"""Checks for india-boundaries-c2011 (V-GEOM-*).

The layer is approximate by decision (ADR-0012), so area deviation is reported, not failed.
What must hold: every census district has exactly one valid polygonal shape; districts do not
overlap beyond the small slivers measured on 2026-12-05; no value-filled area overlaps a claim
or is stranded behind one; no large piece lies where the Survey of India's outline has no land.
"""

from collections.abc import Callable
from typing import Any

import geopandas as gpd
import shapely

from popmap.datasets.india_boundaries.build import EQUAL_AREA, SURVEY_OUTLINE, Boundaries
from popmap.validation import (
    CheckResult,
    Explanation,
    Finding,
    Key,
    load_explanations,
    run_checks,
)

PACKAGE = "popmap.datasets.india_boundaries"
FILE = "india-boundaries-c2011"
EXPECTED_DISTRICTS = 640
MAX_PAIR_OVERLAP_KM2 = 10.0  # largest measured 2026-12-05: 5.52 km² (districts 104/109)
MAX_TOTAL_OVERLAP_KM2 = 10.0  # total measured: 5.52 km²
MAX_CLAIM_OVERLAP_KM2 = 0.01
# The outline is a copy that lacks some real islands. The largest far from its land are Barren
# Island and Narcondam, 8.3 km² each; the smallest reef that was drawn as land had 47.9 km².
MAX_STRAY_KM2 = 10.0
MAX_STRAY_KM = 5.0


def _finding(check: str, area: str, measure: str, diff: float, detail: str) -> Finding:
    return Finding(check, FILE, area, measure, 2011, diff, detail)


def check_units(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-1", "One valid polygonal shape for every census district")
    d = b.districts
    result.compared = len(d)
    for problem in b.problems:
        result.findings.append(_finding(result.check, "*", "build", 0, problem))
    if len(d) != EXPECTED_DISTRICTS or d["unit_id"].nunique() != EXPECTED_DISTRICTS:
        result.findings.append(
            _finding(
                result.check, "*", "districts", len(d) - EXPECTED_DISTRICTS, f"{len(d)} shapes"
            )
        )
    bad = d[~d.is_valid | d.is_empty | ~d.geom_type.isin(["Polygon", "MultiPolygon"])]
    for uid in bad["unit_id"]:
        result.findings.append(
            _finding(result.check, str(uid), "geometry", 0, "invalid, empty or not polygonal")
        )
    return result


def check_overlaps(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-2", "Districts do not overlap beyond the measured slivers")
    d = b.districts[["unit_id", "geometry"]].to_crs(EQUAL_AREA)
    pairs = gpd.sjoin(d, d, predicate="intersects")
    pairs = pairs[pairs["unit_id_left"] < pairs["unit_id_right"]]
    shapes = dict(zip(d["unit_id"], d.geometry, strict=True))
    total = 0.0
    for left, right in zip(pairs["unit_id_left"], pairs["unit_id_right"], strict=True):
        result.compared += 1
        km2 = shapes[left].intersection(shapes[right]).area / 1e6
        total += km2
        if km2 > MAX_PAIR_OVERLAP_KM2:
            result.findings.append(
                _finding(result.check, f"{left}|{right}", "overlap", round(km2, 3), "overlap")
            )
        elif km2 > 0.01:
            result.notes.append(f"{left} and {right} overlap by {km2:.2f} km²")
    if total > MAX_TOTAL_OVERLAP_KM2:
        result.findings.append(
            _finding(result.check, "*", "overlap", round(total, 3), "total overlap")
        )
    result.notes.append(f"total overlap between districts: {total:.2f} km²")
    return result


def check_claims(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-3", "No value-filled area overlaps a claim area")
    filled = b.districts.to_crs(EQUAL_AREA).geometry.union_all()
    for claim_id, geom in zip(
        b.claims["claim_id"], b.claims.to_crs(EQUAL_AREA).geometry, strict=True
    ):
        result.compared += 1
        km2 = filled.intersection(geom).area / 1e6
        if km2 > MAX_CLAIM_OVERLAP_KM2:
            result.findings.append(
                _finding(
                    result.check,
                    str(claim_id),
                    "overlap",
                    round(km2, 3),
                    "claim overlaps filled districts",
                )
            )
        result.notes.append(
            f"{claim_id}: {geom.area / 1e6:,.0f} km²; overlap with filled districts {km2:.4f} km²"
        )
    return result


def check_stranded(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-5", "No district has a filled piece stranded behind a claim")
    for uid, geom in zip(b.districts["unit_id"], b.districts.geometry, strict=True):
        result.compared += 1
        parts = sorted(shapely.get_parts(geom), key=lambda g: g.area, reverse=True)
        for claim_id, claim in zip(b.claims["claim_id"], b.claims.geometry, strict=True):
            if len(parts) < 2 or parts[0].distance(claim) > 0:
                continue
            stranded = [p for p in parts[1:] if p.distance(claim) == 0]
            if stranded:
                km2 = gpd.GeoSeries(stranded, crs=b.districts.crs).to_crs(EQUAL_AREA).area.sum()
                detail = f"{len(stranded)} piece(s) beyond {claim_id}"
                result.findings.append(
                    _finding(result.check, str(uid), "stranded", round(km2 / 1e6, 3), detail)
                )
    return result


def check_stray_land(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-6", "No large piece of a district lies far from official land")
    outlines = b.outline.to_crs(EQUAL_AREA)
    official = outlines.geometry[outlines["outline_id"] == SURVEY_OUTLINE].iloc[0]
    land = shapely.STRtree(shapely.get_parts(official))
    pieces = b.districts[["unit_id", "geometry"]].to_crs(EQUAL_AREA).explode(ignore_index=True)
    pieces = pieces[pieces.area / 1e6 > MAX_STRAY_KM2].reset_index(drop=True)
    result.compared = len(pieces)
    near = land.query(pieces.geometry, predicate="dwithin", distance=MAX_STRAY_KM * 1000)[0]
    far = pieces.drop(index=sorted(set(near)))
    for uid, piece in zip(far["unit_id"], far.geometry, strict=True):
        km = piece.distance(official) / 1000
        detail = f"{km:.0f} km from any land in the Survey of India's outline"
        result.findings.append(
            _finding(result.check, str(uid), "stray land", round(piece.area / 1e6, 3), detail)
        )
    return result


def check_deviation(b: Boundaries) -> CheckResult:
    result = CheckResult("V-GEOM-4", "Shape area vs official census area (reported, not failed)")
    dev = b.districts["deviation_pct"].abs()
    result.compared = len(dev)
    result.notes.append(
        f"median |deviation| {dev.median():.2f}%; "
        f"over 5%: {(dev > 5).sum()}; over 25%: {(dev > 25).sum()}"
    )
    worst = b.districts.assign(abs_dev=dev).sort_values("abs_dev", ascending=False).head(10)
    for row in worst.itertuples():
        result.notes.append(
            f"{row.unit_id} {row.name}: shape {row.polygon_km2:,.0f} km² "
            f"vs census {row.census_km2:,.0f} km² ({row.deviation_pct:+.1f}%)"
        )
    return result


def validate(b: Boundaries, explanations: dict[Key, Explanation] | None = None) -> dict[str, Any]:
    checks: list[Callable[[Boundaries], CheckResult]] = [
        check_units,
        check_overlaps,
        check_claims,
        check_deviation,
        check_stranded,
        check_stray_land,
    ]
    known = load_explanations(PACKAGE) if explanations is None else explanations
    return run_checks(b, checks, known)
