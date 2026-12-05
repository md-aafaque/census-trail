"""Validation checks for the staged census-in-a01 table (Census 2011 Table A-1).

Strict checks cover what Phase 1 uses (India, states and districts: counts, areas and
densities) and the counts at every level. Sub-district areas are ORGI digitisations that
are not reconciled with the Survey of India district areas (the table's Note 2), so their
mismatches are summarised as notes rather than findings, and they must not be used until
they are reconciled (KI-018).
"""

from collections.abc import Callable
from typing import Any

import polars as pl

from popmap.sources.census_in_a01 import FILE_KEY
from popmap.sources.census_in_a01.extract import COUNT_COLUMNS
from popmap.validation import (
    Check,
    CheckResult,
    Explanation,
    Finding,
    Key,
    load_explanations,
    run_checks,
)

PACKAGE = "popmap.sources.census_in_a01"
YEAR = 2011
SEX = ("persons", "males", "females")
TRU = ("total", "rural", "urban")
EXPECTED_STATES = 35
EXPECTED_DISTRICTS = 640
ROUNDING = 0.005  # areas are published to 2 decimals
UPPER_LEVELS = ("india", "state", "district")
AREA_KEY = ["state_code", "district_code", "subdistrict_code"]


def _area(row: dict[str, Any]) -> str:
    code = f"{row['state_code']}/{row['district_code']}"
    return code if row["subdistrict_code"] == "00000" else f"{code}/{row['subdistrict_code']}"


def _finding(check: str, row: dict[str, Any], measure: str, diff: float, detail: str) -> Finding:
    return Finding(check, FILE_KEY, _area(row), measure, YEAR, diff, detail)


def _area_tolerance(children: int) -> float:
    """How far a sum of `children` areas rounded to 2 decimals can drift from its total."""
    return ROUNDING * max(children, 2) + 1e-9


def check_schema(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-SCHEMA-1", "Unique keys; Total, Rural and Urban for every area")
    result.compared = df.height
    keys = [*AREA_KEY, "tru"]
    for row in df.filter(pl.struct(keys).is_duplicated()).iter_rows(named=True):
        result.findings.append(_finding(result.check, row, "key", 0, "duplicate row"))
    sets = df.group_by(AREA_KEY).agg(trus=pl.col("tru").sort(), level=pl.col("level").first())
    for row in sets.filter(pl.col("trus") != pl.lit(sorted(TRU))).iter_rows(named=True):
        result.findings.append(_finding(result.check, row, "tru", 0, f"has {row['trus']}"))
    for column in ("area_km2", "density"):
        bad = df.filter(~pl.col(f"{column}_status").is_in(["value", "not-available"]))
        negative = df.filter((pl.col(f"{column}_status") == "value") & (pl.col(column) < 0))
        for row in bad.iter_rows(named=True):
            result.findings.append(_finding(result.check, row, column, 0, "invalid status"))
        for row in negative.iter_rows(named=True):
            # Rural area worked out as total minus urban in the source spreadsheet can leave
            # floating-point residue such as -0.0004 for wholly urban areas: effectively 0.
            if row[column] > -ROUNDING:
                result.notes.append(
                    f"{_area(row)} {row['tru']} {column} {row[column]:.6f}: floating-point "
                    "residue below the published precision; read as 0"
                )
            else:
                result.findings.append(_finding(result.check, row, column, row[column], "negative"))
    mixed = df.filter(pl.col("area_km2_status") != pl.col("density_status"))
    for row in mixed.iter_rows(named=True):
        detail = f"area {row['area_km2_status']} but density {row['density_status']}"
        result.findings.append(_finding(result.check, row, "density", 0, detail))
    return result


def check_coverage(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-COVER-1", "India, 35 states/UTs and districts 001-640, once each")
    areas = df.filter(pl.col("tru") == "total")
    result.compared = areas.height
    states = sorted(areas.filter(pl.col("level") == "state")["state_code"].to_list())
    wanted_states = [f"{n:02d}" for n in range(1, EXPECTED_STATES + 1)]
    districts = sorted(areas.filter(pl.col("level") == "district")["district_code"].to_list())
    wanted_districts = [f"{n:03d}" for n in range(1, EXPECTED_DISTRICTS + 1)]
    india = areas.filter(pl.col("level") == "india").height
    for label, got, wanted in (
        ("india", [str(india)], ["1"]),
        ("states", states, wanted_states),
        ("districts", districts, wanted_districts),
    ):
        if got != wanted:
            missing = sorted(set(wanted) - set(got))[:10]
            unexpected = sorted(set(got) - set(wanted))[:10]
            repeated = sorted({code for code in got if got.count(code) > 1})[:10]
            detail = (
                f"{len(got)} found; missing {missing}; unexpected {unexpected}; repeated {repeated}"
            )
            result.findings.append(
                Finding(result.check, FILE_KEY, "*", label, YEAR, len(got) - len(wanted), detail)
            )
    subdistricts = areas.filter(pl.col("level") == "subdistrict").height
    result.notes.append(f"{subdistricts} sub-districts")
    return result


def check_sex_sum(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-ARITH-1", "males + females = persons")
    result.compared = df.height
    diffs = df.with_columns(diff=pl.col("persons") - pl.col("males") - pl.col("females"))
    for row in diffs.filter(pl.col("diff") != 0).iter_rows(named=True):
        result.findings.append(
            _finding(result.check, row, f"persons/{row['tru']}", row["diff"], "sex sum")
        )
    return result


def _split(df: pl.DataFrame) -> pl.DataFrame:
    """One row per area with total, rural and urban columns side by side."""
    columns = [*COUNT_COLUMNS, "area_km2", "area_km2_status"]
    total = df.filter(pl.col("tru") == "total").select([*AREA_KEY, "level", *columns])
    for part in ("rural", "urban"):
        other = df.filter(pl.col("tru") == part).select(
            [*AREA_KEY, *(pl.col(c).alias(f"{c}_{part}") for c in columns)]
        )
        total = total.join(other, on=AREA_KEY, how="left")
    return total


def check_rural_urban(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-ARITH-2", "Total = Rural + Urban (counts exactly; areas to rounding)")
    for row in _split(df).iter_rows(named=True):
        for column in COUNT_COLUMNS:
            result.compared += 1
            diff = row[column] - row[f"{column}_rural"] - row[f"{column}_urban"]
            if diff:
                result.findings.append(_finding(result.check, row, column, diff, "T vs R+U"))
        statuses = {
            row["area_km2_status"],
            row["area_km2_status_rural"],
            row["area_km2_status_urban"],
        }
        if statuses != {"value"}:
            if row["area_km2_status"] == "value" and row["level"] in UPPER_LEVELS:
                result.not_evaluable.append(f"{_area(row)}: rural or urban area not available")
            continue
        result.compared += 1
        diff = row["area_km2"] - row["area_km2_rural"] - row["area_km2_urban"]
        if abs(diff) > _area_tolerance(2):
            detail = (
                f"total {row['area_km2']} vs rural {row['area_km2_rural']} "
                f"+ urban {row['area_km2_urban']}"
            )
            result.findings.append(_finding(result.check, row, "area_km2", round(diff, 4), detail))
    return result


def _sum_children(
    result: CheckResult,
    df: pl.DataFrame,
    child: str,
    parent: str,
    keys: list[str],
    strict_area: bool,
    strict_counts: tuple[str, ...] = COUNT_COLUMNS,
) -> None:
    children = (
        df.filter(pl.col("level") == child)
        .group_by([*keys, "tru"])
        .agg(
            *(pl.col(c).sum().alias(f"sum_{c}") for c in COUNT_COLUMNS),
            sum_area=pl.col("area_km2").sum(),
            area_gaps=(pl.col("area_km2_status") != "value").sum(),
            n=pl.len(),
        )
    )
    parents = df.filter(pl.col("level") == parent).join(children, on=[*keys, "tru"], how="left")
    loose: list[tuple[float, str]] = []
    loose_counts: list[str] = []
    for row in parents.iter_rows(named=True):
        if row["n"] is None:
            detail = f"no {child} rows"
            result.findings.append(_finding(result.check, row, f"children/{row['tru']}", 0, detail))
            continue
        for column in COUNT_COLUMNS:
            diff = row[column] - row[f"sum_{column}"]
            if column not in strict_counts:
                if diff:
                    loose_counts.append(f"{_area(row)} {column}/{row['tru']} {diff:+d}")
                continue
            result.compared += 1
            if diff:
                detail = f"{parent} {row[column]} vs {child}s {row[f'sum_{column}']}"
                result.findings.append(
                    _finding(result.check, row, f"{column}/{row['tru']}", diff, detail)
                )
        if row["area_km2_status"] != "value" or row["area_gaps"]:
            if strict_area and row["area_km2_status"] == "value":
                result.not_evaluable.append(
                    f"{_area(row)} {row['tru']}: {row['area_gaps']}/{row['n']} {child} areas NA"
                )
            continue
        diff = round(row["area_km2"] - row["sum_area"], 4)
        if abs(diff) <= _area_tolerance(row["n"]):
            if strict_area:
                result.compared += 1
            continue
        if strict_area:
            result.compared += 1
            detail = f"{parent} {row['area_km2']} vs {child}s {round(row['sum_area'], 4)}"
            result.findings.append(
                _finding(result.check, row, f"area_km2/{row['tru']}", diff, detail)
            )
        else:
            loose.append((diff, f"{_area(row)} {row['area_name']} {row['tru']}"))
    if loose_counts:
        result.notes.append(
            f"{len(loose_counts)} {parent}/{child} village or town counts differ (not checked, "
            f"KI-018): {'; '.join(loose_counts)}"
        )
    if loose:
        loose.sort(key=lambda item: -abs(item[0]))
        examples = "; ".join(f"{label} ({diff:+g} km²)" for diff, label in loose[:5])
        result.notes.append(
            f"{len(loose)} {parent}/{child} area sums differ beyond rounding (not checked, "
            f"KI-018). Largest: {examples}"
        )


def check_aggregation(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-AGG-1", "Sum of districts = state; sum of sub-districts = district")
    _sum_children(result, df, "district", "state", ["state_code"], strict_area=True)
    _sum_children(
        result,
        df,
        "subdistrict",
        "district",
        ["state_code", "district_code"],
        strict_area=False,
        strict_counts=("households", "persons", "males", "females"),
    )
    return result


def check_states_sum_to_india(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-AGG-2", "Sum of states = India")
    _sum_children(
        result,
        df.with_columns(country=pl.lit("00")),
        "state",
        "india",
        ["country"],
        strict_area=True,
    )
    return result


def check_density(df: pl.DataFrame) -> CheckResult:
    """Published density vs persons / area.

    Integer densities are rounded; the others carry full precision. Sub-district
    densities rest on unreconciled areas (KI-018) and are only summarised.
    """
    result = CheckResult("V-DENSITY-1", "Published density = persons / area")
    rows = df.filter(
        (pl.col("area_km2_status") == "value")
        & (pl.col("density_status") == "value")
        & (pl.col("area_km2") > 0)
    ).with_columns(calculated=pl.col("persons") / pl.col("area_km2"))
    loose = 0
    for row in rows.iter_rows(named=True):
        published, calculated = row["density"], row["calculated"]
        tolerance = 0.5 if float(published).is_integer() else 0.005
        ok = abs(published - calculated) <= tolerance + 1e-9
        if row["level"] not in UPPER_LEVELS:
            loose += 0 if ok else 1
            continue
        result.compared += 1
        if not ok:
            detail = f"published {published} vs {round(calculated, 4)} (persons / area)"
            result.findings.append(
                _finding(
                    result.check,
                    row,
                    f"density/{row['tru']}",
                    round(published - calculated, 4),
                    detail,
                )
            )
    if loose:
        result.notes.append(f"{loose} sub-district densities differ from persons / area (KI-018)")
    return result


def check_against_a02(a02: pl.DataFrame | None) -> Check:
    """V-XSRC-1: 2011 persons, males and females agree with Table A-02."""

    def check(df: pl.DataFrame) -> CheckResult:
        result = CheckResult("V-XSRC-1", "2011 population = census-in-a02 (2011)")
        if a02 is None:
            result.not_evaluable.append("census-in-a02 is not staged; run its extract first")
            return result
        reference = a02.filter(
            (pl.col("year") == YEAR)
            & ((pl.col("file_key") != "00/spreadsheet") | (pl.col("level") == "india"))
        ).select("state_code", "district_code", *(pl.col(c).alias(f"a02_{c}") for c in SEX))
        ours = df.filter((pl.col("tru") == "total") & pl.col("level").is_in(UPPER_LEVELS))
        joined = ours.join(reference, on=["state_code", "district_code"], how="full", coalesce=True)
        for row in joined.iter_rows(named=True):
            area = f"{row['state_code']}/{row['district_code']}"
            for column in SEX:
                result.compared += 1
                ours_value, theirs = row[column], row[f"a02_{column}"]
                if ours_value != theirs:
                    diff = (ours_value or 0) - (theirs or 0)
                    detail = f"A-1 {ours_value} vs A-02 {theirs}"
                    result.findings.append(
                        Finding(result.check, FILE_KEY, area, column, YEAR, diff, detail)
                    )
        return result

    return check


def validate(
    df: pl.DataFrame,
    a02: pl.DataFrame | None,
    explanations: dict[Key, Explanation] | None = None,
) -> dict[str, Any]:
    checks: list[Callable[[pl.DataFrame], CheckResult]] = [
        check_schema,
        check_coverage,
        check_sex_sum,
        check_rural_urban,
        check_aggregation,
        check_states_sum_to_india,
        check_density,
        check_against_a02(a02),
    ]
    known = load_explanations(PACKAGE) if explanations is None else explanations
    return run_checks(df, checks, known)
