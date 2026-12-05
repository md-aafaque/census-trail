"""Build india-population from the staged census-in-a02 and census-in-a01 tables.

Implements ADR-0011: units with census areas; count observations with value classes, flags
and notes; derived density (on the area each total covers), sex ratio and growth (over the
real interval, with the source's comparable growth across coverage changes).
"""

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import polars as pl

from popmap.datasets.india_population.notes import ALL, NOTES, NoteSpec, Target
from popmap.datasets.india_population.rules import (
    ALL_DISTRICTS,
    COMPARABLE_GROWTH,
    COVERAGE,
    NOT_COMPARABLE,
    OCCUPIED_KM2,
    SEX,
    SOURCE_ESTIMATED,
    UNCERTAIN_GROWTH,
    CoverageRule,
)

CLASS_RANK = {
    "observed": 0,
    "adjusted": 1,
    "harmonized": 2,
    "source-estimated": 3,
    "interpolated": 4,
    "modelled": 5,
    "estimated": 6,
    "projected": 7,
}
INDIA = ("00", "000")
INDIA_FILE = "00/spreadsheet"
A02_ID, A01_ID = "census-in-a02", "census-in-a01"
COUNT_VARS = {measure: f"pop.{measure}" for measure in SEX}
DENSITY, SEX_RATIO = "density.persons_per_km2", "sex_ratio.females_per_1000_males"
GROWTH, GROWTH_ANNUAL = "growth.pct", "growth.annual_pct"
JK = "01"

OBSERVATION_SCHEMA: dict[str, Any] = {
    "unit_id": pl.String,
    "var_id": pl.String,
    "year": pl.Int16,
    "census_round": pl.Int16,
    "base_year": pl.Int16,
    "value": pl.Float64,
    "status": pl.String,
    "value_class": pl.String,
    "derived": pl.Boolean,
    "method_id": pl.String,
    "basis_value": pl.Float64,
    "note_ids": pl.List(pl.String),
    "flags": pl.List(pl.String),
    "source_id": pl.String,
    "source_file": pl.String,
    "source_file_sha256": pl.String,
    "source_row": pl.Int32,
    "source_column": pl.String,
}


def weakest(*classes: str) -> str:
    return max(classes, key=CLASS_RANK.__getitem__)


def unit_id(state: str, district: str) -> str:
    if (state, district) == INDIA:
        return "in.c2011.country.00"
    if district == "000":
        return f"in.c2011.state.{state}"
    return f"in.c2011.district.{district}"


@dataclass
class Inputs:
    a02: pl.DataFrame
    a02_notes: dict[str, Any]
    a01: pl.DataFrame
    a01_notes: dict[str, Any]
    corrections: list[dict[str, str]]


@dataclass
class Dataset:
    units: pl.DataFrame
    observations: pl.DataFrame
    notes: pl.DataFrame
    problems: list[str] = field(default_factory=list)


@dataclass
class _Obs:
    unit: str
    var: str
    year: int
    census_round: int
    value: float | None
    status: str
    value_class: str
    notes: set[str] = field(default_factory=set)
    flags: set[str] = field(default_factory=set)
    derived: bool = False
    method: str | None = None
    base_year: int | None = None
    basis: float | None = None
    source: tuple[str, str, str, int, str] | None = None  # source, file, sha256, row, column

    def record(self) -> dict[str, object]:
        source = self.source or (None, None, None, None, None)
        return {
            "unit_id": self.unit,
            "var_id": self.var,
            "year": self.year,
            "census_round": self.census_round,
            "base_year": self.base_year,
            "value": self.value,
            "status": self.status,
            "value_class": self.value_class,
            "derived": self.derived,
            "method_id": self.method,
            "basis_value": self.basis,
            "note_ids": sorted(self.notes),
            "flags": sorted(self.flags),
            "source_id": source[0],
            "source_file": source[1],
            "source_file_sha256": source[2],
            "source_row": source[3],
            "source_column": source[4],
        }


class _Builder:
    def __init__(self, inputs: Inputs, notes: Sequence[NoteSpec]) -> None:
        self.inputs = inputs
        self.notes = notes
        self.problems: list[str] = []
        self.unit_notes: dict[str, set[str]] = defaultdict(set)
        self.cell_notes: dict[tuple[str, int, str], set[str]] = defaultdict(set)
        self.marker_hits: dict[str, int] = defaultdict(int)
        self.note_by_marker = {(n.file_key, n.marker): n for n in notes if n.marker}
        self.coverage = {(r.state, r.district, y): r for r in COVERAGE for y in r.years}
        self.not_comparable = {(s, d, y): n for s, d, y, n in NOT_COMPARABLE}
        self.counts: dict[tuple[str, int, str], _Obs] = {}  # (unit, year, measure)
        self.units: dict[str, dict[str, Any]] = {}
        self.area: dict[str, float] = {}

    # ---- units and areas -------------------------------------------------------------
    def build_units(self) -> None:
        a02 = self.inputs.a02
        india_file = a02.filter(pl.col("file_key") == INDIA_FILE)
        names: dict[tuple[str, str], str] = {INDIA: "India"}
        for row in india_file.filter(pl.col("level") == "state").iter_rows(named=True):
            names[(row["state_code"], "000")] = row["area_name"]
        districts = a02.filter((pl.col("file_key") != INDIA_FILE) & (pl.col("level") == "district"))
        for row in districts.iter_rows(named=True):
            names[(row["state_code"], row["district_code"])] = row["area_name"]

        areas = self.inputs.a01.filter(
            (pl.col("tru") == "total") & (pl.col("subdistrict_code") == "00000")
        )
        published = {
            (r["state_code"], r["district_code"]): (r["area_km2"], r["sheet_row"])
            for r in areas.iter_rows(named=True)
        }
        corrected = self._corrections(published)

        for (state, district), name in sorted(names.items()):
            uid = unit_id(state, district)
            level = (
                "country"
                if (state, district) == INDIA
                else ("state" if district == "000" else "district")
            )
            parent = (
                None
                if level == "country"
                else (unit_id(*INDIA) if level == "state" else unit_id(state, "000"))
            )
            area_pub, area_row = published.get((state, district), (None, None))
            if area_pub is None:
                self.problems.append(f"{uid}: no census-in-a01 area")
            basis = corrected.get((state, district), area_pub)
            if basis is not None and (state, district) in (INDIA, (JK, "000")):
                basis -= OCCUPIED_KM2  # A-1 note '&' and Note 4
            self.units[uid] = {
                "unit_id": uid,
                "level": level,
                "state_code": state,
                "district_code": district,
                "name": name,
                "parent_id": parent,
                "area_km2_published": area_pub,
                "area_km2": basis,
                "area_source_row": area_row,
            }
            if basis is not None:
                self.area[uid] = basis

    def _corrections(
        self, published: dict[tuple[str, str], tuple[float, int]]
    ) -> dict[tuple[str, str], float]:
        out: dict[tuple[str, str], float] = {}
        for row in self.inputs.corrections:
            key = (row["state_code"], row["district_code"])
            if row["field"] != "area_km2" or row["tru"] != "total" or key not in published:
                self.problems.append(f"correction not applicable: {row}")
                continue
            if not math.isclose(published[key][0], float(row["original"]), abs_tol=1e-9):
                self.problems.append(
                    f"correction expects {row['original']} at {key}, data has {published[key][0]}"
                )
                continue
            out[key] = float(row["corrected"])
        return out

    # ---- notes -----------------------------------------------------------------------
    def _attach_marker(self, file_key: str, marker: str | None, where: str) -> NoteSpec | None:
        if not marker:
            return None
        note = self.note_by_marker.get((file_key, marker))
        if note is None:
            self.problems.append(f"no note for marker {marker!r} in {file_key} ({where})")
            return None
        self.marker_hits[note.note_id] += 1
        return note

    def _resolve(self, target: Target) -> list[str]:
        if target.district == ALL:
            prefix = target.state
            uids = [u for u, info in self.units.items() if info["state_code"] == prefix]
        else:
            uids = [unit_id(target.state, target.district)]
        found = [u for u in uids if u in self.units]
        if not found:
            self.problems.append(f"note target matches no unit: {target}")
        return found

    def attach_target_notes(self) -> None:
        for note in self.notes:
            for target in note.applies:
                for uid in self._resolve(target):
                    if note.unit_level or not target.years:
                        self.unit_notes[uid].add(note.note_id)
                    else:
                        for year in target.years:
                            for measure in SEX:
                                self.cell_notes[(uid, year, measure)].add(note.note_id)

    # ---- counts ----------------------------------------------------------------------
    def build_counts(self) -> None:
        for row in self.inputs.a02.iter_rows(named=True):
            file_key, state, district = row["file_key"], row["state_code"], row["district_code"]
            in_india_file = file_key == INDIA_FILE
            uid = unit_id(state, district) if row["level"] != "india" else unit_id(*INDIA)
            where = f"row {row['sheet_row']}"
            area_note = self._attach_marker(file_key, row["area_marker"], where)
            if area_note:
                self.unit_notes[uid].add(area_note.note_id)
            row_notes = {
                n.note_id
                for n in (
                    self._attach_marker(file_key, row["year_marker"], where),
                    self._attach_marker(file_key, row["row_marker"], where),
                )
                if n
            }
            for measure in SEX:
                cell = (uid, row["year"], measure)
                self.cell_notes[cell] |= row_notes
                note = self._attach_marker(file_key, row[f"{measure}_marker"], where)
                if note:
                    self.cell_notes[cell].add(note.note_id)
            if in_india_file and row["level"] == "state":
                # India-file state rows only lend their notes; values come from state files.
                continue
            for measure in SEX:
                self.counts[(uid, row["year"], measure)] = self._count(row, uid, measure)

    def _count(self, row: dict[str, Any], uid: str, measure: str) -> _Obs:
        state, district, year = row["state_code"], row["district_code"], row["year"]
        value_class = "observed" if year == 2011 else "adjusted"
        notes: set[str] = set()
        for rule in SOURCE_ESTIMATED:
            if (
                rule.state == state
                and (district in rule.districts or ALL_DISTRICTS in rule.districts)
                and year in rule.years
                and measure in rule.measures
            ):
                value_class = "source-estimated"
                notes.add(rule.note_id)
        flags: set[str] = set()
        coverage = self.coverage.get((state, district, year))
        if coverage:
            flags.add(coverage.flag)
            notes.add(coverage.note_id)
        if (state, district, year) in self.not_comparable:
            flags.add("not-comparable")
            notes.add(self.not_comparable[(state, district, year)])
        value = row[measure]
        return _Obs(
            unit=uid,
            var=COUNT_VARS[measure],
            year=year,
            census_round=row["census_round"],
            value=float(value) if value is not None else None,
            status=row[f"{measure}_status"],
            value_class=value_class,
            notes=notes,
            flags=flags,
            source=(A02_ID, row["file_key"], row["file_sha256"], row["sheet_row"], measure),
        )

    def index(self) -> None:
        """Attach collected cell notes and index counts by census round."""
        self.by_round: dict[tuple[str, int, str], _Obs] = {}
        for (uid, year, measure), obs in self.counts.items():
            obs.notes |= self.cell_notes.get((uid, year, measure), set())
            obs.notes |= self.unit_notes.get(uid, set()) & _CELL_RELEVANT
            self.by_round[(uid, obs.census_round, measure)] = obs
        self.children: dict[str, list[str]] = defaultdict(list)
        for uid, info in self.units.items():
            if info["parent_id"]:
                self.children[info["parent_id"]].append(uid)

    def propagate(self) -> None:
        """Aggregates inherit estimate flags from their parts, and India inherits coverage
        flags from its states (ADR-0011 §6). States first, so India sees their flags."""
        for level in ("state", "country"):
            for parent in [u for u, info in self.units.items() if info["level"] == level]:
                for (uid, rnd, measure), obs in self.by_round.items():
                    if uid != parent:
                        continue
                    parts = [
                        self.by_round[(child, rnd, measure)]
                        for child in self.children[parent]
                        if (child, rnd, measure) in self.by_round
                    ]
                    if obs.value_class != "source-estimated" and any(
                        p.value_class == "source-estimated"
                        or "includes-source-estimates" in p.flags
                        for p in parts
                    ):
                        obs.flags.add("includes-source-estimates")
                    if level == "country":
                        for part in parts:
                            obs.flags |= part.flags & {"partial-coverage", "coverage-uncertain"}
                            if part.status != "value":
                                obs.flags.add("partial-coverage")

    # ---- coverage areas --------------------------------------------------------------
    def covered_area(self, uid: str, census_round: int) -> float | None:
        """The area (km²) the unit's persons figure for this round actually covers."""
        info = self.units[uid]
        if info["level"] == "country":
            total = 0.0
            for child in self.children[uid]:
                obs = self.by_round.get((child, census_round, "persons"))
                if obs is None or obs.status != "value":
                    continue
                part = self.covered_area(child, census_round)
                if part is None:
                    return None
                total += part
            return total
        obs = self.by_round.get((uid, census_round, "persons"))
        year = obs.year if obs else census_round
        rule: CoverageRule | None = self.coverage.get(
            (info["state_code"], info["district_code"], year)
        )
        if rule and rule.covered_districts:
            covered = [
                self.area.get(unit_id(info["state_code"], d)) for d in rule.covered_districts
            ]
            if any(a is None for a in covered):
                return None
            return sum(a for a in covered if a is not None) + rule.extra_km2
        if rule and rule.extra_km2:
            return rule.extra_km2
        return self.area.get(uid)

    # ---- derived values --------------------------------------------------------------
    def derive(self) -> list[_Obs]:
        out: list[_Obs] = []
        for (uid, rnd, measure), persons in sorted(self.by_round.items()):
            if measure != "persons":
                continue
            out.append(self._density(uid, rnd, persons))
            males = self.by_round.get((uid, rnd, "males"))
            females = self.by_round.get((uid, rnd, "females"))
            if males and females:
                out.append(self._sex_ratio(uid, rnd, males, females))
        for uid in sorted(self.units):
            out.extend(self._growth(uid))
        return out

    def _derived(self, base: _Obs, var: str, method: str, *inputs: _Obs) -> _Obs:
        return _Obs(
            unit=base.unit,
            var=var,
            year=base.year,
            census_round=base.census_round,
            value=None,
            status="value",
            value_class=weakest(*(i.value_class for i in inputs)),
            notes=set().union(*(i.notes for i in inputs)),
            flags=set().union(*(i.flags for i in inputs)),
            derived=True,
            method=method,
        )

    def _density(self, uid: str, rnd: int, persons: _Obs) -> _Obs:
        obs = self._derived(persons, DENSITY, "density.v1", persons)
        info = self.units[uid]
        rule = self.coverage.get((info["state_code"], info["district_code"], persons.year))
        area = self.covered_area(uid, rnd)
        obs.basis = area
        if persons.status != "value":
            obs.status = "not-available"
        elif "not-comparable" in persons.flags or (rule is not None and not rule.density):
            obs.status = "not-applicable"
        elif not area:
            obs.status = "not-available"
            self.problems.append(f"{uid} {persons.year}: no area for density")
        else:
            obs.value = (persons.value or 0.0) / area
        return obs

    def _sex_ratio(self, uid: str, rnd: int, males: _Obs, females: _Obs) -> _Obs:
        obs = self._derived(males, SEX_RATIO, "sex_ratio.v1", males, females)
        obs.basis = males.value
        if males.status != "value" or females.status != "value" or not males.value:
            obs.status = "not-available"
        else:
            obs.value = 1000.0 * (females.value or 0.0) / males.value
        return obs

    def _growth(self, uid: str) -> list[_Obs]:
        info = self.units[uid]
        state, district = info["state_code"], info["district_code"]
        series = sorted(
            (o for (u, _, m), o in self.by_round.items() if u == uid and m == "persons"),
            key=lambda o: o.year,
        )
        out: list[_Obs] = []
        base: _Obs | None = None
        skipped: list[_Obs] = []
        for end in series:
            if end.status != "value":
                if base is not None:
                    skipped.append(end)
                continue
            if base is None:
                base = end
                continue
            pct_obs = self._derived(end, GROWTH, "growth.pct.v1", base, end)
            annual = self._derived(end, GROWTH_ANNUAL, "growth.annual.v1", base, end)
            years = end.year - base.year
            for obs in (pct_obs, annual):
                obs.base_year, obs.basis = base.year, base.value
                for gap in skipped:  # why the interval is longer than one round
                    obs.notes |= gap.notes
            skipped = []
            pct: float | None = None
            if "not-comparable" in base.flags or "not-comparable" in end.flags:
                status = "not-applicable"
            elif self.covered_area(uid, base.census_round) != self.covered_area(
                uid, end.census_round
            ):
                status, pct = self._comparable(uid, state, district, end, pct_obs, annual)
            elif base.value:
                status, pct = "value", ((end.value or 0.0) / base.value - 1.0) * 100.0
            else:
                status = "not-applicable"
            for state_d, district_d, year, note in UNCERTAIN_GROWTH:
                if (state_d, district_d, year) == (state, district, end.year):
                    for obs in (pct_obs, annual):
                        obs.flags.add("coverage-uncertain")
                        obs.notes.add(note)
            pct_obs.status = annual.status = status
            if status == "value" and pct is not None:
                pct_obs.value = pct
                annual.value = ((1.0 + pct / 100.0) ** (1.0 / years) - 1.0) * 100.0
            out += [pct_obs, annual]
            base = end
        return out

    def _comparable(
        self, uid: str, state: str, district: str, end: _Obs, *obs: _Obs
    ) -> tuple[str, float | None]:
        for o in obs:
            o.flags.add("coverage-change")
        for file_key, s, d, year, note in COMPARABLE_GROWTH:
            if (s, d, year) != (state, district, end.year):
                continue
            rows = self.inputs.a02.filter(
                (pl.col("file_key") == file_key)
                & (pl.col("state_code") == s)
                & (pl.col("district_code") == d)
                & (pl.col("year") == year)
            )
            if rows.height != 1 or rows["variation_pct_status"][0] != "value":
                self.problems.append(f"{uid} {year}: comparable growth not found in {file_key}")
                return "not-applicable", None
            for o in obs:
                o.value_class = weakest(o.value_class, "adjusted")
                o.notes.add(note)
                o.method = (
                    "growth.comparable.v1" if o.var == GROWTH else "growth.annual.comparable.v1"
                )
            return "value", float(rows["variation_pct"][0])
        return "not-applicable", None

    # ---- assembly --------------------------------------------------------------------
    def notes_table(self) -> pl.DataFrame:
        texts = {"census-in-a02": self.inputs.a02_notes, "census-in-a01": self.inputs.a01_notes}
        records = []
        for note in self.notes:
            text = note.summary
            if note.file_key:
                staged = texts[note.source_id].get(note.file_key, {}).get("notes", [])
                lines = {e["sheet_row"]: e["text"] for e in staged}
                missing = [r for r in note.rows if r not in lines]
                if missing:
                    self.problems.append(f"{note.note_id}: note rows {missing} not in staged notes")
                text = " ".join(lines[r] for r in note.rows if r in lines)
            if (
                note.marker
                and not self.marker_hits.get(note.note_id)
                and note.source_id == "census-in-a02"
            ):
                self.problems.append(f"{note.note_id}: marker {note.marker!r} matches no cell")
            records.append(
                {
                    "note_id": note.note_id,
                    "source_id": note.source_id,
                    "file_key": note.file_key,
                    "marker": note.marker,
                    "text": text,
                    "summary": note.summary,
                }
            )
        columns = ("note_id", "source_id", "file_key", "marker", "text", "summary")
        if not records:
            return pl.DataFrame(schema=dict.fromkeys(columns, pl.String))
        return pl.DataFrame(records).sort("note_id")


# Unit-level notes that also belong on every cell of the unit (they qualify the numbers).
_CELL_RELEVANT = frozenset({"a01.at"})


def build(inputs: Inputs, notes: Sequence[NoteSpec] = NOTES) -> Dataset:
    builder = _Builder(inputs, notes)
    builder.build_units()
    builder.attach_target_notes()
    builder.build_counts()
    builder.index()
    builder.propagate()
    derived = builder.derive()
    note_vars = {note.note_id: note.vars for note in notes}
    every = [*builder.counts.values(), *derived]
    for obs in every:
        obs.notes = {
            n for n in obs.notes if not note_vars.get(n) or obs.var.startswith(note_vars[n])
        }
    observations = pl.DataFrame(
        [o.record() for o in every],
        schema=OBSERVATION_SCHEMA,
        orient="row",
    ).sort(["unit_id", "var_id", "year"])
    units = pl.DataFrame(
        [
            {**info, "note_ids": sorted(builder.unit_notes.get(uid, set()))}
            for uid, info in sorted(builder.units.items())
        ]
    )
    notes_table = builder.notes_table()
    return Dataset(
        units=units, observations=observations, notes=notes_table, problems=builder.problems
    )
