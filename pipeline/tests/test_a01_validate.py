"""A-1 validation tests on tiny hand-made tables. All names and numbers are obviously fake."""

from typing import Any

import polars as pl

from popmap.sources.census_in_a01.stage import SCHEMA
from popmap.sources.census_in_a01.validate import (
    check_against_a02,
    check_aggregation,
    check_density,
    check_rural_urban,
    check_schema,
)


def row(
    state: str, district: str, tru: str, persons: int, area: float | None, density: float | None
) -> dict[str, Any]:
    level = "india" if state == "00" else "state" if district == "000" else "district"
    base: dict[str, Any] = dict.fromkeys(SCHEMA)
    base.update(
        file_key="a01/spreadsheet", file_sha256="0" * 64, sheet="Sheet1", sheet_row=1,
        state_code=state, district_code=district, subdistrict_code="00000", level=level,
        area_name="FAKE", tru=tru, villages_inhabited=0, villages_uninhabited=0, towns=0,
        households=persons // 4, persons=persons, males=persons // 2,
        females=persons - persons // 2,
        area_km2=area, area_km2_status="value" if area is not None else "not-available",
        area_km2_raw=str(area), density=density,
        density_status="value" if density is not None else "not-available",
        density_raw=str(density),
    )  # fmt: skip
    return base


def area_rows(
    state: str, district: str, total: tuple[int, float], rural: tuple[int, float]
) -> list[dict[str, Any]]:
    (pt, at), (pr, ar) = total, rural
    pu, au = pt - pr, round(at - ar, 2)

    def density(people: int, area: float) -> float:
        return float(round(people / area)) if area else 0.0

    return [
        row(state, district, "total", pt, at, density(pt, at)),
        row(state, district, "rural", pr, ar, density(pr, ar)),
        row(state, district, "urban", pu, au, density(pu, au)),
    ]


def frame(rows: list[dict[str, Any]]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=SCHEMA, orient="row")


def test_rural_urban_must_add_up_to_total() -> None:
    rows = area_rows("99", "001", (1000, 10.0), (600, 8.0))
    rows[1]["area_km2"] = 8.5  # rural area no longer fits
    findings = check_rural_urban(frame(rows)).findings
    assert [(f.measure, f.diff) for f in findings] == [("area_km2", -0.5)]


def test_area_sums_allow_rounding_that_grows_with_the_number_of_districts() -> None:
    state = area_rows("99", "000", (3000, 30.03), (1800, 24.02))
    districts = [*area_rows("99", "001", (1000, 10.01), (600, 8.01)),
                 *area_rows("99", "002", (1000, 10.01), (600, 8.0)),
                 *area_rows("99", "003", (1000, 10.0), (600, 8.0))]  # fmt: skip

    def state_findings() -> list[tuple[str, str, float]]:
        findings = check_aggregation(frame([*state, *districts])).findings
        return [(f.area, f.measure, f.diff) for f in findings if f.area == "99/000"]

    assert state_findings() == []
    state[0]["area_km2"] = 31.0
    assert state_findings() == [("99/000", "area_km2/total", 0.98)]


def test_density_uses_rounding_for_integers_and_precision_otherwise() -> None:
    rows = [
        row("99", "001", "total", 1000, 3.0, 333.0),
        row("99", "002", "total", 1000, 3.0, 333.3333),
    ]
    assert check_density(frame(rows)).findings == []
    rows[0]["density"] = 334.0
    rows[1]["density"] = 333.34
    findings = check_density(frame(rows)).findings
    assert sorted(f.area for f in findings) == ["99/001", "99/002"]


def test_floating_point_residue_is_a_note_not_a_finding() -> None:
    rows = area_rows("99", "001", (1000, 10.0), (0, 0.0))
    rows[1].update(area_km2=-0.0004, density=0.0)
    result = check_schema(frame(rows))
    assert result.findings == [] and "read as 0" in result.notes[0]
    rows[1]["area_km2"] = -1.0
    assert [f.measure for f in check_schema(frame(rows)).findings] == ["area_km2"]


def test_population_must_match_a02() -> None:
    ours = frame([row("99", "001", "total", 1000, 10.0, 100.0)])
    a02 = pl.DataFrame(
        {"file_key": ["99/spreadsheet"], "level": ["district"], "year": [2011],
         "state_code": ["99"], "district_code": ["001"],
         "persons": [1001], "males": [500], "females": [501]}
    )  # fmt: skip
    findings = check_against_a02(a02)(ours).findings
    assert [(f.measure, f.diff) for f in findings] == [("persons", -1), ("females", -1)]
    assert check_against_a02(None)(ours).not_evaluable
