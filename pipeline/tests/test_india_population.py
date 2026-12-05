"""india-population builder tests on a tiny, obviously fake country ("99"/"98" codes)."""

from typing import Any

import polars as pl
import pytest

from popmap.datasets.india_population.build import Inputs, build
from popmap.sources.census_in_a01.stage import SCHEMA as A01_SCHEMA
from popmap.sources.census_in_a02.stage import SCHEMA as A02_SCHEMA

YEARS = (1991, 2001, 2011)


def a02_row(
    file: str, state: str, district: str, year: int, persons: int | None, **extra: Any
) -> dict[str, Any]:
    level = "india" if state == "00" else "state" if district == "000" else "district"
    row: dict[str, Any] = dict.fromkeys(A02_SCHEMA)
    males = None if persons is None else persons // 2
    row.update(
        file_key=file, file_sha256="0" * 64, sheet="A-2", sheet_row=1, state_code=state,
        district_code=district, level=level, area_name=f"FAKE {state}/{district}", year=year,
        census_round=year, persons=persons, males=males,
        females=None if persons is None else persons - persons // 2,
    )  # fmt: skip
    for measure in ("persons", "males", "females"):
        row[f"{measure}_status"] = "value" if persons is not None else "not-available"
    for measure in ("variation_abs", "variation_pct"):
        row[f"{measure}_status"] = "not-applicable"
    row.update(extra)
    return row


def a01_row(state: str, district: str, area: float, density: float) -> dict[str, Any]:
    level = "india" if state == "00" else "state" if district == "000" else "district"
    row: dict[str, Any] = dict.fromkeys(A01_SCHEMA)
    row.update(
        file_key="a01/spreadsheet", file_sha256="0" * 64, sheet="Sheet1", sheet_row=1,
        state_code=state, district_code=district, subdistrict_code="00000", level=level,
        area_name="FAKE", tru="total", area_km2=area, area_km2_status="value",
        density=density, density_status="value",
    )  # fmt: skip
    return row


def country(
    district_2: dict[int, int | None] | None = None, state_98: dict[int, int | None] | None = None
) -> Inputs:
    d1 = {1991: 100, 2001: 121, 2011: 144}
    d2 = district_2 or {1991: 200, 2001: 220, 2011: 242}
    s98 = state_98 or {1991: 50, 2001: 60, 2011: 70}
    rows = []
    for year in YEARS:
        s99 = d1[year] + (d2[year] or 0)
        rows += [
            a02_row("99/spreadsheet", "99", "000", year, s99),
            a02_row("99/spreadsheet", "99", "001", year, d1[year]),
            a02_row("99/spreadsheet", "99", "002", year, d2[year]),
            a02_row("98/spreadsheet", "98", "000", year, s98[year]),
            a02_row("00/spreadsheet", "99", "000", year, s99),
            a02_row("00/spreadsheet", "98", "000", year, s98[year]),
            a02_row("00/spreadsheet", "00", "000", year, s99 + (s98[year] or 0)),
        ]
    areas = [a01_row("00", "000", 40.0, 0.0), a01_row("99", "000", 30.0, 0.0),
             a01_row("99", "001", 10.0, 0.0), a01_row("99", "002", 20.0, 0.0),
             a01_row("98", "000", 10.0, 0.0)]  # fmt: skip
    return Inputs(
        a02=pl.DataFrame(rows, schema=A02_SCHEMA, orient="row"),
        a02_notes={},
        a01=pl.DataFrame(areas, schema=A01_SCHEMA, orient="row"),
        a01_notes={},
        corrections=[],
    )


def values(ds: Any, unit: str, var: str) -> dict[int, tuple[Any, ...]]:
    rows = ds.observations.filter((pl.col("unit_id") == unit) & (pl.col("var_id") == var))
    return {r["year"]: (r["value"], r["status"], r["base_year"], r["value_class"], r["flags"])
            for r in rows.iter_rows(named=True)}  # fmt: skip


def test_classes_density_and_growth() -> None:
    ds = build(country(), notes=())
    persons = values(ds, "in.c2011.district.001", "pop.persons")
    assert persons[2011][3] == "observed" and persons[2001][3] == "adjusted"
    density = values(ds, "in.c2011.district.001", "density.persons_per_km2")
    assert density[2011][0] == pytest.approx(14.4)
    growth = values(ds, "in.c2011.district.001", "growth.pct")
    assert growth[2001][:3] == (pytest.approx(21.0), "value", 1991)
    annual = values(ds, "in.c2011.district.001", "growth.annual_pct")
    assert annual[2001][0] == pytest.approx(((121 / 100) ** 0.1 - 1) * 100)
    units = {r["unit_id"]: r["parent_id"] for r in ds.units.iter_rows(named=True)}
    assert units["in.c2011.district.001"] == "in.c2011.state.99"
    assert units["in.c2011.state.99"] == "in.c2011.country.00"
    assert ds.problems == []


def test_growth_spans_a_missing_census() -> None:
    ds = build(country(district_2={1991: 200, 2001: None, 2011: 242}), notes=())
    growth = values(ds, "in.c2011.district.002", "growth.pct")
    assert set(growth) == {2011}
    assert growth[2011][:3] == (pytest.approx(21.0), "value", 1991)
    assert (
        values(ds, "in.c2011.district.002", "density.persons_per_km2")[2001][1] == "not-available"
    )


def test_india_covers_only_states_with_figures() -> None:
    ds = build(country(state_98={1991: None, 2001: 60, 2011: 70}), notes=())
    density = values(ds, "in.c2011.country.00", "density.persons_per_km2")
    assert density[1991][0] == pytest.approx(300 / 30.0)  # state 98's area left out
    assert "partial-coverage" in density[1991][4]
    growth = values(ds, "in.c2011.country.00", "growth.pct")
    assert growth[2001][1] == "not-applicable"  # coverage changed and no comparable figure
    assert "coverage-change" in growth[2001][4]


def test_unmapped_markers_and_stale_corrections_are_problems() -> None:
    inputs = country()
    inputs.a02 = inputs.a02.with_columns(
        pl.when((pl.col("district_code") == "001") & (pl.col("year") == 2001))
        .then(pl.lit("%"))
        .otherwise(pl.col("year_marker"))
        .alias("year_marker")
    )
    inputs.corrections = [{"state_code": "99", "district_code": "001", "field": "area_km2",
                           "tru": "total", "original": "11.0", "corrected": "12.0"}]  # fmt: skip
    problems = build(inputs, notes=()).problems
    assert any("no note for marker '%'" in p for p in problems)
    assert any("correction expects 11.0" in p for p in problems)
