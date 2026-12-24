"""Build, check and publish india-boundaries-c2011 (only if the checks pass)."""

from pathlib import Path
from typing import Any

import polars as pl

from popmap import __version__
from popmap.datasets import india_population
from popmap.datasets.india_boundaries import APPROXIMATE_NOTE, ATTRIBUTION, DATASET_ID, VERSION
from popmap.datasets.india_boundaries.build import BoundaryError, build
from popmap.datasets.india_boundaries.checks import validate
from popmap.hashing import sha256_file
from popmap.report import git_version, write_report
from popmap.staging import StageError, write_json


def run(root: Path) -> tuple[dict[str, Any], Path, Path | None]:
    units_path = (
        root
        / "published"
        / f"{india_population.DATASET_ID}@{india_population.VERSION}"
        / "units.parquet"
    )
    if not units_path.is_file():
        raise StageError(f"{units_path} not found; run `popmap derive india-population` first")
    try:
        b = build(root / "raw" / "datameet-in-maps", pl.read_parquet(units_path))
    except BoundaryError as exc:
        raise StageError(str(exc)) from exc
    report = validate(b)
    folder = root / "published" / f"{DATASET_ID}@{VERSION}"
    published: Path | None = None
    digest = "not published"
    if report["result"] == "pass":
        folder.mkdir(parents=True, exist_ok=True)
        files: dict[str, dict[str, Any]] = {}
        for name, frame in (
            ("districts", b.districts),
            ("states", b.states),
            ("country", b.country),
            ("claims", b.claims),
            ("outline", b.outline),
        ):
            path = folder / f"{name}.parquet"
            temporary = path.with_name(f"{path.name}.tmp")
            frame.to_parquet(temporary, index=False)
            temporary.replace(path)
            files[path.name] = {"sha256": sha256_file(path), "features": len(frame)}
        digest = files["districts.parquet"]["sha256"]
        write_json(
            folder / "manifest.json",
            {
                "dataset_id": DATASET_ID,
                "version": VERSION,
                "popmap_version": __version__,
                "code": git_version(),
                "decision": (
                    "ADR-0012: free, no-login source for Phase 1; "
                    "official sources before scale or monetisation"
                ),
                "attribution": ATTRIBUTION,
                "approximate_note": APPROXIMATE_NOTE,
                "inputs": [
                    *b.inputs,
                    {
                        "input": f"{india_population.DATASET_ID}/units.parquet",
                        "sha256": sha256_file(units_path),
                    },
                ],
                "corrections": b.corrections,
                "files": files,
                "crs": "EPSG:4326",
                "validation": "pass",
            },
        )
        published = folder
    _, md_path = write_report(report, root / "reports" / DATASET_ID, DATASET_ID, digest)
    return report, md_path, published
