"""Validation tests on tiny hand-made tables. All names and numbers are obviously fake."""

from typing import Any

import polars as pl

from popmap.sources.census_in_a02.stage import SCHEMA
from popmap.sources.census_in_a02.validate import (
    check_coverage,
    check_districts_sum_to_state,
    check_growth,
    check_sex_sum,
    validate,
)
from popmap.validation import Explanation


def row(file: str, district: str, year: int, persons: int | None, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = dict.fromkeys(SCHEMA)
    males = extra.pop("males", None if persons is None else persons // 2)
    females = extra.pop("females", None if persons is None else persons - persons // 2)
    base.update(
        file_key=file,
        file_sha256="0" * 64,
        sheet="A-2",
        sheet_row=1,
        state_code="99",
        district_code=district,
        level="state" if district == "000" else "district",
        area_name="TESTLAND",
        year=year,
        census_round=year,
        persons=persons,
        males=males,
        females=females,
        variation_abs_status="not-applicable",
        variation_pct_status="not-applicable",
    )
    for measure, value in (("persons", persons), ("males", males), ("females", females)):
        base[f"{measure}_status"] = "value" if value is not None else "not-available"
    base.update(extra)
    return base


def frame(*rows: dict[str, Any]) -> pl.DataFrame:
    return pl.DataFrame(list(rows), schema=SCHEMA, orient="row")


F = "99/spreadsheet"


def arith_explanations(report: dict[str, Any]) -> list[str | None]:
    check = next(item for item in report["checks"] if item["check"] == "V-ARITH-1")
    return [finding["explained_by"] for finding in check["findings"]]


def test_sex_sum_findings_need_an_exact_explanation() -> None:
    df = frame(row(F, "000", 1901, 100, males=50, females=49))
    assert [item.diff for item in check_sex_sum(df).findings] == [1]

    key = ("V-ARITH-1", F, "99/000", "persons", 1901)
    matched = validate(df, {key: Explanation(1, "fake reason")})
    assert arith_explanations(matched) == ["fake reason"]
    assert matched["stale_explanations"] == []

    wrong = validate(df, {key: Explanation(2, "wrong amount")})
    assert arith_explanations(wrong) == [None]
    assert wrong["stale_explanations"] == [list(key)]
    assert wrong["result"] == "fail"

    clean = validate(frame(row(F, "000", 1901, 100)), {key: Explanation(1, "no longer needed")})
    assert clean["stale_explanations"] == [list(key)]


def test_district_sums_skip_years_with_missing_districts() -> None:
    df = frame(
        row(F, "000", 1901, 30),
        row(F, "001", 1901, 10),
        row(F, "002", 1901, None),
        row(F, "000", 1911, 30),
        row(F, "001", 1911, 10),
        row(F, "002", 1911, 21),
    )
    result = check_districts_sum_to_state(df)
    assert {(item.measure, item.year, item.diff) for item in result.findings} == {
        ("persons", 1911, -1),
        ("females", 1911, -1),
    }
    assert len(result.not_evaluable) == 3  # persons, males and females for 1901


def test_growth_compares_absolute_and_rounded_percentage() -> None:
    df = frame(
        row(F, "000", 1901, 1000),
        row(
            F,
            "000",
            1911,
            1100,
            variation_abs=100,
            variation_abs_status="value",
            variation_pct=10.0,
            variation_pct_status="value",
        ),
        row(
            F,
            "000",
            1921,
            1210,
            variation_abs=105,
            variation_abs_status="value",
            variation_pct=9.55,
            variation_pct_status="value",
        ),
    )
    findings = check_growth(df).findings
    assert [(item.measure, item.year, item.diff) for item in findings] == [
        ("variation_abs", 1921, -5)
    ]


def growth_row(
    year: int, persons: int | None, abs_: int | None, pct: float | None
) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if abs_ is not None:
        extra.update(variation_abs=abs_, variation_abs_status="value")
    if pct is not None:
        extra.update(variation_pct=pct, variation_pct_status="value")
    return row(F, "001", year, persons, **extra)


def test_growth_across_a_missing_census_uses_the_last_available_base() -> None:
    df = frame(
        growth_row(1971, 1000, None, None),
        row(F, "001", 1981, None),  # no census
        growth_row(1991, 1500, 500, 50.0),  # measured from 1971, as A-02 does for Assam
    )
    result = check_growth(df)
    assert result.findings == []
    assert len(result.notes) == 1 and "from 1971" in result.notes[0]


def test_growth_catches_a_swapped_digit_but_accepts_a_percentage_from_the_counts() -> None:
    df = frame(
        growth_row(1971, 404961, None, None),
        row(F, "001", 1981, None),
        growth_row(1991, 618653, 231692, 52.77),  # true change 213,692 (Darrang 1991)
    )
    findings = check_growth(df).findings
    assert [(f.measure, f.year, f.diff) for f in findings] == [("variation_abs", 1991, 18000)]


def test_growth_flags_a_variation_with_no_earlier_count() -> None:
    df = frame(row(F, "001", 1951, None), growth_row(1961, 100, 10, 10.0))
    findings = check_growth(df).findings
    assert [(f.measure, f.detail) for f in findings] == [
        ("variation_abs", "variation published but no earlier count to measure from")
    ]


def test_coverage_requires_district_codes_001_to_640_once_each() -> None:
    rows = [row(F, f"{n:03d}", 2011, 10) for n in range(1, 640)]
    rows.append(row("98/spreadsheet", "001", 2011, 10))  # 001 again in another file; 640 missing
    df = frame(*rows)
    (finding,) = [f for f in check_coverage(df).findings if f.measure == "districts"]
    assert "missing ['640']" in finding.detail and "repeated ['001']" in finding.detail
