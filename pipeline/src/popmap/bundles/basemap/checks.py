"""Checks for the basemap bundle (V-MAP-*). The bundle is written only if both pass.

- V-MAP-1: every tile of the source is there, with exactly its drawn layers, byte for byte.
- V-MAP-2: the files stay within the size budget.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from popmap.bundles.basemap import BUNDLE_ID, LAYERS, SIZE_BUDGET_BYTES
from popmap.bundles.basemap.pmtiles import Archive, layers, read
from popmap.validation import CheckResult, Finding, run_checks


@dataclass(frozen=True)
class Trimmed:
    name: str
    source: Archive
    data: bytes  # the trimmed archive, as it will be written


def drawn(tile: bytes) -> list[tuple[str, bytes]]:
    return [(name, body) for name, body in layers(tile) if name in LAYERS]


def check_tiles(files: list[Trimmed]) -> CheckResult:
    result = CheckResult("V-MAP-1", "Every tile present, its drawn layers byte for byte")
    for f in files:
        trimmed = read(f.data)
        ours, theirs = trimmed.by_tile(), f.source.by_tile()
        same: dict[tuple[int, int], bool] = {}  # contents compared once, however often reused
        wrong = set(ours) ^ set(theirs)
        for tile_id in set(ours) & set(theirs):
            a, b = ours[tile_id], theirs[tile_id]
            key = (a.offset, b.offset)
            if key not in same:
                same[key] = layers(trimmed.tile(a)) == drawn(f.source.tile(b))
            if not same[key]:
                wrong.add(tile_id)
        result.compared += len(set(ours) | set(theirs))
        if wrong:
            detail = f"{len(wrong)} tiles missing, added or changed, such as ID {min(wrong)}"
            result.findings.append(
                Finding(result.check, BUNDLE_ID, f.name, "tiles", 0, len(wrong), detail)
            )
    return result


def check_size(files: list[Trimmed]) -> CheckResult:
    result = CheckResult("V-MAP-2", "Files stay within the size budget")
    result.compared = len(files)
    for f in files:
        before = len(f.source.data)
        result.notes.append(f"{f.name}: {before:,} → {len(f.data):,} bytes")
    excess = sum(len(f.data) for f in files) - SIZE_BUDGET_BYTES
    if excess > 0:
        detail = f"over the budget of {SIZE_BUDGET_BYTES:,} bytes"
        result.findings.append(Finding(result.check, BUNDLE_ID, "*", "bytes", 0, excess, detail))
    return result


def validate(files: list[Trimmed]) -> dict[str, Any]:
    checks: list[Callable[[list[Trimmed]], CheckResult]] = [check_tiles, check_size]
    return run_checks(files, checks, {})
