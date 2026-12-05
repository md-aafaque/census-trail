"""Checks for the built india-population dataset (V-DERIVE-*).

They test the dataset's structure, the premises of every explicit rule (rules.py) against
the staged data, the derived values against the census's own published figures, and the
growth intervals. Findings follow the shared framework: a finding passes only if this
package's explained.toml documents it exactly.
"""

from collections import defaultdict
from collections.abc import Callable
from typing import Any

import polars as pl

from popmap.datasets.india_population.build import CLASS_RANK, GROWTH, GROWTH_ANNUAL, Dataset
from popmap.datasets.india_population.rules import (
    COVERAGE,
    NAGALAND_ESTIMATED,
    SOURCE_ESTIMATED,
    TUENSANG,
)
from popmap.validation import (
    CheckResult,
    Explanation,
    Finding,
    Key,
    load_explanations,
    run_checks,
)

PACKAGE = "popmap.datasets.india_population"
FILE = "india-population"
STATUSES = ("value", "not-available", "not-applicable")


def _finding(check: str, area: str, measure: str, year: int, diff: float, detail: str) -> Finding:
    return Finding(check, FILE, area, measure, year, diff, detail)


def check_structure(ds: Dataset) -> CheckResult:
    result = CheckResult("V-DERIVE-1", "Dataset structure, classes, notes and build problems")
    o = ds.observations
    result.compared = o.height
    for problem in ds.problems:
        result.findings.append(_finding(result.check, "*", "build", 0, 0, problem))
    for row in o.filter(pl.struct("unit_id", "var_id", "year").is_duplicated()).iter_rows(
        named=True
    ):
        result.findings.append(
            _finding(result.check, row["unit_id"], row["var_id"], row["year"], 0, "duplicate")
        )
    bad = o.filter(
        ~pl.col("status").is_in(STATUSES)
        | ~pl.col("value_class").is_in(list(CLASS_RANK))
        | ((pl.col("status") == "value") != pl.col("value").is_not_null())
        | (pl.col("derived") & pl.col("method_id").is_null())
        | (~pl.col("derived") & pl.col("source_file").is_null())
    )
    for row in bad.iter_rows(named=True):
        result.findings.append(
            _finding(result.check, row["unit_id"], row["var_id"], row["year"], 0, "invalid row")
        )
    known_notes = set(ds.notes["note_id"])
    used = {n for notes in o["note_ids"] for n in notes} | {
        n for notes in ds.units["note_ids"] for n in notes
    }
    for note in sorted(used - known_notes):
        result.findings.append(_finding(result.check, "*", "note", 0, 0, f"unknown note {note}"))
    for uid in sorted(set(o["unit_id"]) - set(ds.units["unit_id"])):
        result.findings.append(
            _finding(result.check, uid, "unit", 0, 0, "observation for an unknown unit")
        )
    return result


def _persons(a02: pl.DataFrame, file_key: str) -> dict[tuple[str, int], int | None]:
    rows = a02.filter(pl.col("file_key") == file_key)
    return {
        (r["district_code"], r["year"]): r["persons"] if r["persons_status"] == "value" else None
        for r in rows.iter_rows(named=True)
    }


def check_rules(a02: pl.DataFrame) -> Callable[[Dataset], CheckResult]:
    """V-DERIVE-2: the premises behind rules.py still hold in the staged data."""

    def check(ds: Dataset) -> CheckResult:
        result = CheckResult("V-DERIVE-2", "Rule premises hold in the source data")
        jk = _persons(a02, "01/spreadsheet")
        for district in sorted({d for d, _ in jk}):
            result.compared += 1
            a, b, c = jk.get((district, 1941)), jk.get((district, 1951)), jk.get((district, 1961))
            if a is None or b is None or c is None or abs(b - (a + c) / 2) > 0.5:
                result.findings.append(
                    _finding(
                        result.check,
                        f"01/{district}",
                        "persons",
                        1951,
                        0,
                        f"1951 {b} is not the mean of {a} and {c}",
                    )
                )
        ng = _persons(a02, "13/spreadsheet")
        for year in (1901, 1911, 1921, 1931, 1941, 1951):
            result.compared += 1
            parts = [ng.get((d, year)) for d in NAGALAND_ESTIMATED]
            total = sum(p for p in parts if p is not None) + (
                ng.get((TUENSANG, year)) or 0 if year == 1951 else 0
            )
            if None in parts or ng.get(("000", year)) != total:
                result.findings.append(
                    _finding(
                        result.check,
                        "13/000",
                        "persons",
                        year,
                        (ng.get(("000", year)) or 0) - total,
                        "state is not the sum of the estimated districts",
                    )
                )
        # Every state-year with missing districts is either fully covered or listed in COVERAGE.
        listed = {(r.state, y) for r in COVERAGE if r.district == "000" for y in r.years}
        files = a02.filter(pl.col("file_key") != "00/spreadsheet")
        states = files.filter((pl.col("level") == "state") & (pl.col("persons_status") == "value"))
        sums = (
            files.filter(pl.col("level") == "district")
            .group_by("file_key", "year")
            .agg(
                available=pl.col("persons").filter(pl.col("persons_status") == "value").sum(),
                gaps=(pl.col("persons_status") != "value").sum(),
            )
        )
        for row in (
            states.join(sums, on=["file_key", "year"])
            .filter(pl.col("gaps") > 0)
            .iter_rows(named=True)
        ):
            result.compared += 1
            full = row["persons"] > row["available"]
            if not full and (row["state_code"], row["year"]) not in listed:
                result.findings.append(
                    _finding(
                        result.check,
                        f"{row['state_code']}/000",
                        "coverage",
                        row["year"],
                        0,
                        "total equals the sum of available districts but no coverage rule",
                    )
                )
            if full and (row["state_code"], row["year"]) in listed:
                result.findings.append(
                    _finding(
                        result.check,
                        f"{row['state_code']}/000",
                        "coverage",
                        row["year"],
                        0,
                        "coverage rule for a total that includes the missing districts",
                    )
                )
        for rule in SOURCE_ESTIMATED:
            result.compared += 1
            hit = ds.observations.filter(
                (pl.col("value_class") == "source-estimated")
                & pl.col("note_ids").list.contains(rule.note_id)
            )
            if hit.height == 0:
                result.findings.append(
                    _finding(
                        result.check,
                        f"{rule.state}/*",
                        "rule",
                        rule.years[0],
                        0,
                        f"estimate rule {rule.note_id} matches nothing",
                    )
                )
        return result

    return check


def check_density_against_census(a01: pl.DataFrame) -> Callable[[Dataset], CheckResult]:
    """V-DERIVE-3: 2011 densities equal the census's published densities (Table A-1)."""

    def check(ds: Dataset) -> CheckResult:
        result = CheckResult("V-DERIVE-3", "2011 density = census-published density (A-1)")
        published = {
            (r["state_code"], r["district_code"]): r["density"]
            for r in a01.filter(
                (pl.col("tru") == "total") & (pl.col("subdistrict_code") == "00000")
            ).iter_rows(named=True)
        }
        units = {
            r["unit_id"]: (r["state_code"], r["district_code"])
            for r in ds.units.iter_rows(named=True)
        }
        ours = ds.observations.filter(
            (pl.col("var_id") == "density.persons_per_km2") & (pl.col("year") == 2011)
        )
        for row in ours.iter_rows(named=True):
            result.compared += 1
            pub = published.get(units[row["unit_id"]])
            if pub is None or row["value"] is None:
                result.findings.append(
                    _finding(result.check, row["unit_id"], "density", 2011, 0, "missing")
                )
                continue
            tolerance = 0.5 if float(pub).is_integer() else 0.005
            if abs(row["value"] - pub) > tolerance + 1e-9:
                result.findings.append(
                    _finding(
                        result.check,
                        row["unit_id"],
                        "density",
                        2011,
                        round(row["value"] - pub, 4),
                        f"ours {row['value']:.4f} vs published {pub}",
                    )
                )
        return result

    return check


def check_growth(ds: Dataset) -> CheckResult:
    """V-DERIVE-4: growth uses the previous available census, and its arithmetic holds."""
    result = CheckResult("V-DERIVE-4", "Growth intervals and arithmetic")
    o = ds.observations
    persons = {
        (r["unit_id"], r["year"]): r
        for r in o.filter(pl.col("var_id") == "pop.persons").iter_rows(named=True)
    }
    available: dict[str, list[int]] = defaultdict(list)
    for (uid, year), r in sorted(persons.items()):
        if r["status"] == "value":
            available[uid].append(year)
    for row in o.filter(pl.col("var_id").is_in([GROWTH, GROWTH_ANNUAL])).iter_rows(named=True):
        result.compared += 1
        uid, year, base = row["unit_id"], row["year"], row["base_year"]
        years = available[uid]
        where = (result.check, uid, row["var_id"], year)
        if year not in years or base not in years or years.index(year) != years.index(base) + 1:
            result.findings.append(
                _finding(*where, 0, f"base {base} is not the previous available census")
            )
            continue
        if (
            "coverage-change" in row["flags"]
            and row["status"] == "value"
            and "comparable" not in (row["method_id"] or "")
        ):
            result.findings.append(
                _finding(*where, 0, "recomputed growth across a coverage change")
            )
        if row["status"] != "value" or "comparable" in (row["method_id"] or ""):
            continue
        p0, p1 = persons[(uid, base)]["value"], persons[(uid, year)]["value"]
        expected = (
            (p1 / p0 - 1) * 100
            if row["var_id"] == GROWTH
            else ((p1 / p0) ** (1 / (year - base)) - 1) * 100
        )
        if abs(row["value"] - expected) > 1e-9:
            result.findings.append(
                _finding(*where, round(row["value"] - expected, 6), "arithmetic")
            )
    return result


def validate(
    ds: Dataset,
    a02: pl.DataFrame,
    a01: pl.DataFrame,
    explanations: dict[Key, Explanation] | None = None,
) -> dict[str, Any]:
    checks: list[Callable[[Dataset], CheckResult]] = [
        check_structure,
        check_rules(a02),
        check_density_against_census(a01),
        check_growth,
    ]
    known = load_explanations(PACKAGE) if explanations is None else explanations
    return run_checks(ds, checks, known)
