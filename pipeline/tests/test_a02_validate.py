"""Validation tests on tiny hand-made tables. All names and numbers are obviously fake."""

from typing import Any

import polars as pl

from popmap.sources.census_in_a02.stage import SCHEMA
from popmap.sources.census_in_a02.validate import (
    Explanation,
    check_districts_sum_to_state,
    check_growth,
    check_sex_sum,
    validate,
)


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
