"""Build, check and publish india-population.

Validation runs before anything is published: a dataset that fails gets a report but no
published files.
"""

import csv
import hashlib
import io
import json
from importlib import resources
from pathlib import Path
from typing import Any

import polars as pl

from popmap import __version__
from popmap.datasets.india_population import DATASET_ID, VERSION
from popmap.datasets.india_population.build import Dataset, Inputs, build
from popmap.datasets.india_population.checks import validate
from popmap.hashing import sha256_file
from popmap.report import git_version, write_report
from popmap.staging import StageError, write_json, write_parquet

CORRECTIONS = "census-in-a01.csv"


def _corrections() -> tuple[list[dict[str, str]], str]:
    text = resources.files("popmap.corrections").joinpath(CORRECTIONS).read_text("utf-8")
    return list(csv.DictReader(io.StringIO(text))), hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_inputs(staged: Path) -> tuple[Inputs, list[dict[str, str]]]:
    paths = {
        "census-in-a02/rows.parquet": staged / "census-in-a02" / "rows.parquet",
        "census-in-a02/notes.json": staged / "census-in-a02" / "notes.json",
        "census-in-a01/rows.parquet": staged / "census-in-a01" / "rows.parquet",
        "census-in-a01/notes.json": staged / "census-in-a01" / "notes.json",
    }
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise StageError(f"staged inputs missing: {missing}; run extract for both sources")
    corrections, corrections_sha = _corrections()
    inputs = Inputs(
        a02=pl.read_parquet(paths["census-in-a02/rows.parquet"]),
        a02_notes=json.loads(paths["census-in-a02/notes.json"].read_text(encoding="utf-8")),
        a01=pl.read_parquet(paths["census-in-a01/rows.parquet"]),
        a01_notes=json.loads(paths["census-in-a01/notes.json"].read_text(encoding="utf-8")),
        corrections=corrections,
    )
    manifest_inputs = [
        {"input": name, "sha256": sha256_file(path)} for name, path in sorted(paths.items())
    ] + [{"input": f"corrections/{CORRECTIONS}", "sha256": corrections_sha}]
    return inputs, manifest_inputs


def _counts(ds: Dataset) -> dict[str, Any]:
    o = ds.observations
    return {
        "units": ds.units.height,
        "observations": o.height,
        "notes": ds.notes.height,
        "by_variable_and_status": {
            f"{var}/{status}": n
            for var, status, n in o.group_by("var_id", "status")
            .len()
            .sort("var_id", "status")
            .iter_rows()
        },
        "by_value_class": dict(o.group_by("value_class").len().sort("value_class").iter_rows()),
    }


def run(root: Path) -> tuple[dict[str, Any], Path, Path | None]:
    """Build and check the dataset; publish it only if the checks pass."""
    inputs, manifest_inputs = load_inputs(root / "staged")
    ds = build(inputs)
    report = validate(ds, inputs.a02, inputs.a01)
    folder = root / "published" / f"{DATASET_ID}@{VERSION}"
    published: Path | None = None
    digest = "not published"
    if report["result"] == "pass":
        folder.mkdir(parents=True, exist_ok=True)
        files: dict[str, dict[str, Any]] = {}
        for name, frame in (
            ("units", ds.units),
            ("observations", ds.observations),
            ("notes", ds.notes),
        ):
            path = folder / f"{name}.parquet"
            write_parquet(frame, path)
            files[path.name] = {"sha256": sha256_file(path), "rows": frame.height}
        digest = files["observations.parquet"]["sha256"]
        write_json(
            folder / "manifest.json",
            {
                "dataset_id": DATASET_ID,
                "version": VERSION,
                "popmap_version": __version__,
                "code": git_version(),
                "inputs": manifest_inputs,
                "files": files,
                "counts": _counts(ds),
                "validation": "pass",
            },
        )
        published = folder
    _, md_path = write_report(report, root / "reports" / DATASET_ID, DATASET_ID, digest)
    return report, md_path, published
