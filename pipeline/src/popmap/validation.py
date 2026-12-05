"""Validation framework: findings, documented explanations and the check runner.

A check compares figures and returns findings. A finding passes only if the source's
`explained.toml` documents the same check, file, area, measure and year with the exact same
difference, together with its reason (usually a note printed in the source, or exact
arithmetic). Explanations that match no finding fail the run, so the list cannot go stale.
"""

import tomllib
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from importlib import resources
from typing import Any

import polars as pl

Key = tuple[str, str, str, str, int]  # check, file, area, measure, year


@dataclass(frozen=True)
class Finding:
    check: str
    file: str
    area: str  # "<state code>/<district code>[/<sub-district code>]"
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


type Check = Callable[[pl.DataFrame], CheckResult]


def load_explanations(package: str) -> dict[Key, Explanation]:
    """Read `explained.toml` from a source package."""
    text = resources.files(package).joinpath("explained.toml").read_text("utf-8")
    table: dict[Key, Explanation] = {}
    for entry in tomllib.loads(text).get("explained", []):
        for year, diff in entry["diffs"].items():
            key = (entry["check"], entry["file"], entry["area"], entry["measure"], int(year))
            if key in table:
                raise ValueError(f"explained.toml lists {key} twice")
            table[key] = Explanation(float(diff), entry["reason"])
    return table


def run_checks[T](
    subject: T,
    checks: Sequence[Callable[[T], CheckResult]],
    explanations: dict[Key, Explanation],
) -> dict[str, Any]:
    """Run checks on a subject (a staged table or a built dataset) and match explanations."""
    used: set[Key] = set()
    results = []
    for check in checks:
        result = check(subject)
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
