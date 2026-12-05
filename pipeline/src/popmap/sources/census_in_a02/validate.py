"""Validation checks for the staged census-in-a02 table.

Check IDs follow the project methodology (V-SCHEMA-1, V-COVER-1, V-ARITH-1, V-AGG-1,
V-AGG-2, V-DUP-1, V-GROWTH-1). A comparison that does not match is a finding. A finding
passes only if explained.toml documents the same check, file, area, measure, year and
exact difference. Explanations that no longer match anything are reported too, so the
list cannot go stale.
"""

import tomllib
from dataclasses import asdict, dataclass, field
from importlib import resources
from typing import Any

import polars as pl

from popmap.sources.census_in_a02.stage import DECADAL_ROUNDS

INDIA_FILE = "00/spreadsheet"
SEX_MEASURES = ("persons", "males", "females")
EXPECTED_DISTRICTS = 640  # Census 2011 districts; A-02 state files list exactly this many
PCT_TOLERANCE = 0.011  # published percentages are rounded to 2 decimals

Key = tuple[str, str, str, str, int]  # check, file, area, measure, year


@dataclass(frozen=True)
class Finding:
    check: str
    file: str
    area: str  # "<state code>/<district code>"
    measure: str
    year: int
    diff: float
    detail: str
    explained_by: str | None = None


@dataclass
class CheckResult:
    check: str
    title: str
    compared: int = 0
    findings: list[Finding] = field(default_factory=list)
    not_evaluable: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # consistent, but worth knowing

    @property
    def unexplained(self) -> list[Finding]:
        return [item for item in self.findings if item.explained_by is None]


@dataclass(frozen=True)
class Explanation:
    diff: float
    reason: str


def load_explanations() -> dict[Key, Explanation]:
    package = resources.files("popmap.sources.census_in_a02")
    data = tomllib.loads(package.joinpath("explained.toml").read_text("utf-8"))
    table: dict[Key, Explanation] = {}
    for entry in data["explained"]:
        for year, diff in entry["diffs"].items():
            key = (entry["check"], entry["file"], entry["area"], entry["measure"], int(year))
            table[key] = Explanation(float(diff), entry["reason"])
    return table


def _area(row: dict[str, object]) -> str:
    return f"{row['state_code']}/{row['district_code']}"


def _is_value(measure: str) -> pl.Expr:
    return pl.col(f"{measure}_status") == "value"


def check_schema(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-SCHEMA-1", "Unique keys, valid statuses, no negative counts")
    keys = ["file_key", "state_code", "district_code", "year"]
    result.compared = df.height
    for row in df.filter(pl.struct(keys).is_duplicated()).iter_rows(named=True):
        result.findings.append(
            Finding(result.check, row["file_key"], _area(row), "key", row["year"], 0, "duplicate")
        )
    for measure in (*SEX_MEASURES, "variation_abs", "variation_pct"):
        bad = df.filter(
            ~pl.col(f"{measure}_status").is_in(["value", "not-available", "not-applicable"])
        )
        negative = (
            df.filter(_is_value(measure) & (pl.col(measure) < 0))
            if measure in SEX_MEASURES
            else df.clear()
        )
        for row in pl.concat([bad, negative]).iter_rows(named=True):
            result.findings.append(
                Finding(
                    result.check, row["file_key"], _area(row), measure, row["year"], 0, "invalid"
                )
            )
    return result


def check_coverage(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-COVER-1", "Every expected area has every census round")
    areas = df.group_by("file_key", "state_code", "district_code").agg(
        rounds=pl.col("census_round").sort(), level=pl.col("level").first()
    )
    result.compared = areas.height
    expected_rounds = sorted(DECADAL_ROUNDS)
    for row in areas.iter_rows(named=True):
        if row["rounds"] != expected_rounds:
            result.findings.append(
                Finding(
                    result.check,
                    row["file_key"],
                    _area(row),
                    "rounds",
                    0,
                    0,
                    f"rounds {row['rounds']}",
                )
            )
    india = areas.filter(pl.col("file_key") == INDIA_FILE)
    wanted = {f"{n:02d}" for n in range(36)}
    if set(india["state_code"]) != wanted or india.height != len(wanted):
        result.findings.append(
            Finding(
                result.check,
                INDIA_FILE,
                "*",
                "areas",
                0,
                0,
                "India file must list India and 35 states/UTs",
            )
        )
    # Census 2011 district codes are national: each must appear once, and together they
    # must be exactly 001-640.
    codes = areas.filter(pl.col("level") == "district")["district_code"].to_list()
    expected_codes = {f"{n:03d}" for n in range(1, EXPECTED_DISTRICTS + 1)}
    repeated = sorted({code for code in codes if codes.count(code) > 1})
    if len(codes) != EXPECTED_DISTRICTS or set(codes) != expected_codes or repeated:
        missing = sorted(expected_codes - set(codes))
        extra = sorted(set(codes) - expected_codes)
        detail = (
            f"{len(codes)} district blocks; missing {missing[:10]}, "
            f"unexpected {extra[:10]}, repeated {repeated[:10]}"
        )
        result.findings.append(
            Finding(result.check, "*", "*", "districts", 0, len(codes) - EXPECTED_DISTRICTS, detail)
        )
    return result


def check_sex_sum(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-ARITH-1", "males + females = persons")
    rows = df.filter(_is_value("persons") & _is_value("males") & _is_value("females"))
    result.compared = rows.height
    diffs = rows.with_columns(diff=pl.col("persons") - pl.col("males") - pl.col("females"))
    for row in diffs.filter(pl.col("diff") != 0).iter_rows(named=True):
        detail = f"persons {row['persons']} vs males+females {row['males'] + row['females']}"
        result.findings.append(
            Finding(
                result.check,
                row["file_key"],
                _area(row),
                "persons",
                row["year"],
                row["diff"],
                detail,
            )
        )
    return result


def check_districts_sum_to_state(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-AGG-1", "Sum of districts = state total")
    files = df.filter(pl.col("file_key") != INDIA_FILE)
    for measure in SEX_MEASURES:
        sums = (
            files.filter(pl.col("level") == "district")
            .group_by("file_key", "state_code", "year")
            .agg(total=pl.col(measure).sum(), gaps=(~_is_value(measure)).sum(), n=pl.len())
        )
        states = files.filter((pl.col("level") == "state") & _is_value(measure))
        joined = states.join(sums, on=["file_key", "state_code", "year"], how="inner")
        for row in joined.iter_rows(named=True):
            if row["gaps"]:
                gap = f"{row['gaps']}/{row['n']} districts not available"
                result.not_evaluable.append(f"{row['file_key']} {measure} {row['year']}: {gap}")
                continue
            result.compared += 1
            diff = row[measure] - row["total"]
            if diff:
                detail = f"state {row[measure]} vs districts {row['total']}"
                result.findings.append(
                    Finding(
                        result.check,
                        row["file_key"],
                        _area(row),
                        measure,
                        row["year"],
                        diff,
                        detail,
                    )
                )
    return result


def check_states_sum_to_india(df: pl.DataFrame) -> CheckResult:
    result = CheckResult("V-AGG-2", "Sum of states = India total (by census round)")
    india_file = df.filter(pl.col("file_key") == INDIA_FILE)
    for measure in SEX_MEASURES:
        sums = (
            india_file.filter((pl.col("level") == "state") & _is_value(measure))
            .group_by("census_round")
            .agg(total=pl.col(measure).sum())
        )
        india = india_file.filter((pl.col("level") == "india") & _is_value(measure))
        for row in india.join(sums, on="census_round").iter_rows(named=True):
            result.compared += 1
            diff = row[measure] - row["total"]
            if diff:
                detail = f"India {row[measure]} vs states {row['total']}"
                result.findings.append(
                    Finding(result.check, INDIA_FILE, "00/000", measure, row["year"], diff, detail)
                )
    return result


def check_duplicates_agree(df: pl.DataFrame) -> CheckResult:
    result = CheckResult(
        "V-DUP-1", "State totals in the India file = state totals in each state file"
    )
    india = df.filter((pl.col("file_key") == INDIA_FILE) & (pl.col("level") == "state"))
    states = df.filter((pl.col("file_key") != INDIA_FILE) & (pl.col("level") == "state"))
    joined = india.join(
        states, on=["state_code", "year"], how="full", suffix="_state", coalesce=True
    )
    for row in joined.iter_rows(named=True):
        for measure in SEX_MEASURES:
            result.compared += 1
            left = (row[f"{measure}_status"], row[measure])
            right = (row[f"{measure}_status_state"], row[f"{measure}_state"])
            if left != right:
                detail = f"India file {left} vs state file {right}"
                result.findings.append(
                    Finding(
                        result.check,
                        INDIA_FILE,
                        f"{row['state_code']}/000",
                        measure,
                        row["year"],
                        0,
                        detail,
                    )
                )
    return result


def check_growth(df: pl.DataFrame) -> CheckResult:
    """Published variation vs the counts.

    "Variation since the preceding census" is measured from the last census that has a
    figure. When the census just before is not available (Assam 1981), the published
    variation spans the longer interval; such rows are checked against that earlier base
    and listed in the notes, because they are not decadal changes.
    """
    result = CheckResult("V-GROWTH-1", "Published variation = recalculated from the counts")
    block = ["file_key", "state_code", "district_code"]
    ordered = df.sort([*block, "year"])
    for (file_key, _state, _district), rows in ordered.group_by(block, maintain_order=True):
        last_year: int | None = None  # the latest earlier census with a count
        last_persons: int | None = None
        just_before_ok = False  # whether the immediately preceding row had a count
        for row in rows.sort("year").iter_rows(named=True):
            has_count = row["persons_status"] == "value"
            if has_count and last_persons is not None:
                _check_one_growth(result, row, last_year, last_persons, just_before_ok)
            elif has_count and row["variation_abs_status"] == "value":
                result.findings.append(
                    Finding(
                        result.check,
                        str(file_key),
                        _area(row),
                        "variation_abs",
                        row["year"],
                        0,
                        "variation published but no earlier count to measure from",
                    )
                )
            if has_count:
                last_year, last_persons = row["year"], row["persons"]
            just_before_ok = has_count
    return result


def _check_one_growth(
    result: CheckResult,
    row: dict[str, Any],
    base_year: int | None,
    base: int,
    just_before_ok: bool,
) -> None:
    where = (result.check, row["file_key"], _area(row))
    if row["variation_abs_status"] != "value" or row["variation_pct_status"] != "value":
        if just_before_ok:
            result.compared += 1
            result.findings.append(
                Finding(
                    *where, "variation_missing", row["year"], 0, "published variation not available"
                )
            )
        else:  # nothing published across a gap: expected, and nothing to compare
            result.not_evaluable.append(
                f"{row['file_key']} {_area(row)} {row['year']}: no variation published "
                f"after a census without figures"
            )
        return
    result.compared += 1
    change = row["persons"] - base
    if not just_before_ok:
        result.notes.append(
            f"{row['file_key']} {_area(row)} {row['area_name']} {row['year']}: published "
            f"variation is measured from {base_year} (no figures for the census in between)"
        )
    if row["variation_abs"] != change:
        detail = f"published {row['variation_abs']} vs recalculated {change} (base {base_year})"
        result.findings.append(
            Finding(*where, "variation_abs", row["year"], row["variation_abs"] - change, detail)
        )
    if base == 0:
        result.findings.append(
            Finding(*where, "variation_pct", row["year"], 0, f"base year {base_year} has 0 people")
        )
        return
    # The percentage passes if it agrees, at its printed precision, with either the
    # published absolute change (which may legitimately differ from the counts, as in
    # Nagaland) or the counts themselves (when the absolute figure is the faulty one).
    published = round(row["variation_pct"], 2)
    from_abs = round(row["variation_abs"] / base * 100, 2)
    from_counts = round(change / base * 100, 2)
    if min(abs(published - from_abs), abs(published - from_counts)) > PCT_TOLERANCE:
        detail = (
            f"published {row['variation_pct']} vs {from_abs} (from the published change) "
            f"or {from_counts} (from the counts)"
        )
        result.findings.append(
            Finding(
                *where,
                "variation_pct",
                row["year"],
                round(row["variation_pct"] - from_abs, 4),
                detail,
            )
        )


CHECKS = (
    check_schema,
    check_coverage,
    check_sex_sum,
    check_districts_sum_to_state,
    check_states_sum_to_india,
    check_duplicates_agree,
    check_growth,
)


def validate(
    df: pl.DataFrame, explanations: dict[Key, Explanation] | None = None
) -> dict[str, Any]:
    explanations = load_explanations() if explanations is None else explanations
    used: set[Key] = set()
    results = []
    for check in CHECKS:
        result = check(df)
        matched = []
        for item in result.findings:
            key = (item.check, item.file, item.area, item.measure, item.year)
            known = explanations.get(key)
            if known is not None and known.diff == item.diff:
                used.add(key)
                item = Finding(**{**asdict(item), "explained_by": known.reason})
            matched.append(item)
        result.findings = matched
        results.append(result)
    stale = [list(key) for key in explanations if key not in used]
    unexplained = sum(len(result.unexplained) for result in results)
    return {
        "result": "pass" if unexplained == 0 and not stale else "fail",
        "unexplained_findings": unexplained,
        "stale_explanations": stale,
        "checks": [
            {
                "check": result.check,
                "title": result.title,
                "compared": result.compared,
                "findings": [asdict(item) for item in result.findings],
                "not_evaluable": result.not_evaluable,
                "notes": result.notes,
            }
            for result in results
        ],
    }
