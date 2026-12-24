"""Build, check and write the india-web bundle (only if every check passes)."""

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import polars as pl

from popmap import __version__
from popmap.bundles.india_web import (
    ATOLLS,
    BUNDLE_ID,
    INPUTS,
    MAX_ZOOM,
    OVERVIEW_SIMPLIFY_M,
    QUANTIZATION,
    ROUNDS,
    SIMPLIFY_M,
    VARIABLES,
    VERSION,
)
from popmap.bundles.india_web.checks import Bundle, validate
from popmap.bundles.india_web.data import (
    build_locators,
    build_notes,
    build_sources,
    build_units,
    build_values,
    published_densities,
    unit_order,
)
from popmap.bundles.india_web.geometry import build_geometry
from popmap.datasets import india_boundaries
from popmap.datasets.india_boundaries.build import SURVEY_OUTLINE
from popmap.hashing import sha256_file
from popmap.manifest import load_manifest
from popmap.report import git_version, write_report
from popmap.sources import natural_earth
from popmap.staging import StageError, write_json

NE_KEY = "land-10m"
NE_LINES_KEY = "boundary-lines-land-10m"
A01_SOURCE = "census-in-a01"
LINES = "landBorder, coast, loc, lac, claimedBorder"


def _json_default(value: object) -> object:
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    raise TypeError(f"cannot serialize {type(value).__name__}")


def serialize(payload: object) -> bytes:
    """Compact, stable JSON: the same input always gives the same bytes."""
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, default=_json_default)
    return text.encode("utf-8")


def _inputs(root: Path) -> tuple[Path, Path, tuple[Path, Path], list[dict[str, str]]]:
    published = root / "published"
    population, boundaries = (published / name for name in INPUTS)
    for folder in (population, boundaries):
        if not (folder / "manifest.json").is_file():
            raise StageError(f"{folder} not found; derive it first")
    raw_ne = root / "raw" / natural_earth.SOURCE_ID
    record = load_manifest(raw_ne, natural_earth.SOURCE_ID).get(NE_KEY)
    if record is None:
        raise StageError(f"run `popmap fetch {natural_earth.SOURCE_ID}` first")
    ne_zip = raw_ne / record.path
    if not ne_zip.is_file() or sha256_file(ne_zip) != record.sha256:
        raise StageError(f"{ne_zip} is missing or differs from its manifest")
    lines_record = load_manifest(raw_ne, natural_earth.SOURCE_ID).get(NE_LINES_KEY)
    if lines_record is None:
        raise StageError(f"run `popmap fetch {natural_earth.SOURCE_ID}` first")
    ne_lines = raw_ne / lines_record.path
    if not ne_lines.is_file() or sha256_file(ne_lines) != lines_record.sha256:
        raise StageError(f"{ne_lines} is missing or differs from its manifest")
    inputs = [
        {
            "input": f"{name}/manifest.json",
            "sha256": sha256_file(published / name / "manifest.json"),
        }
        for name in INPUTS
    ] + [
        {"input": f"{natural_earth.SOURCE_ID}/{r.path}", "sha256": r.sha256}
        for r in (record, lines_record)
    ]
    a01 = root / "staged" / A01_SOURCE
    if not (a01 / "rows.parquet").is_file():
        raise StageError(f"{a01} not found; extract {A01_SOURCE} first")
    inputs.append(
        {"input": f"staged/{A01_SOURCE}/rows.parquet", "sha256": sha256_file(a01 / "rows.parquet")}
    )
    return population, boundaries, (ne_zip, ne_lines), inputs


def build(root: Path) -> tuple[Bundle, list[dict[str, str]]]:
    population, boundaries, ne_zip, inputs = _inputs(root)
    units = pl.read_parquet(population / "units.parquet")
    observations = pl.read_parquet(population / "observations.parquet")
    notes = pl.read_parquet(population / "notes.parquet")
    districts = pl.from_pandas(
        gpd.read_parquet(boundaries / "districts.parquet").drop(columns="geometry")
    )

    outlines = gpd.read_parquet(boundaries / "outline.parquet").set_index("outline_id")

    geometry = build_geometry(boundaries, *ne_zip)
    order = unit_order(units)
    shapes = {
        r["unit_id"]: (r["polygon_km2"], r["deviation_pct"])
        for r in districts.iter_rows(named=True)
    }
    a01 = pl.read_parquet(root / "staged" / A01_SOURCE / "rows.parquet")
    alt_names = {
        r["unit_id"]: [r["source_name"]]
        for r in districts.iter_rows(named=True)
        if r["source_name"] and r["source_name"].strip().lower() != r["name"].strip().lower()
    }
    unit_docs = build_units(
        units, order, shapes, geometry.labels, published_densities(a01, units), alt_names
    )
    values = build_values(observations, units, order)
    locators, problems = build_locators(observations, order)
    bundle_notes = build_notes(notes)
    sources = build_sources(root / "raw", observations)

    files = {
        "geo.topo.json": serialize(geometry.detail.topology),
        "geo-overview.topo.json": serialize(geometry.overview.topology),
        "units.json": serialize({"units": unit_docs}),
        "notes.json": serialize(bundle_notes),
        "sources.json": serialize(sources),
        "locators.json": serialize({"census-in-a02": locators}),
        **{f"values/{var}.json": serialize(doc) for var, doc in values.items()},
    }
    bundle = Bundle(
        geometry=geometry,
        units=unit_docs,
        values=values,
        notes=bundle_notes,
        sources=sources,
        locators={"census-in-a02": locators},
        files=files,
        observations=observations,
        published_units=units,
        official=outlines.geometry[SURVEY_OUTLINE],
        problems=problems,
    )
    return bundle, inputs


def _manifest(bundle: Bundle, inputs: list[dict[str, str]]) -> dict[str, Any]:
    files = {
        name: {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "gzipBytes": len(gzip.compress(data, 9, mtime=0)),
        }
        for name, data in sorted(bundle.files.items())
    }
    return {
        "bundle": BUNDLE_ID,
        "version": VERSION,
        "popmapVersion": __version__,
        "code": git_version(),
        "inputs": inputs,
        "rounds": list(ROUNDS),
        "variables": list(VARIABLES),
        "units": len(bundle.units),
        "geometry": {
            "file": "geo.topo.json",
            "objects": {"units": "districts and claims", "lines": LINES},
            "claims": sorted(bundle.geometry.claims),
            "simplifyMetres": SIMPLIFY_M,
            "quantization": QUANTIZATION,
            "maxZoom": MAX_ZOOM,
            "lineKm": bundle.geometry.detail.line_km,
            "overview": {
                "file": "geo-overview.topo.json",
                "use": "the first view, until the detail has loaded",
                "simplifyMetres": OVERVIEW_SIMPLIFY_M,
                "simplifyMetresExcept": {ATOLLS: SIMPLIFY_M},
                "lineKm": bundle.geometry.overview.line_km,
            },
            "cleaningRepairs": bundle.geometry.repairs,
        },
        "attribution": {
            "boundaries": india_boundaries.ATTRIBUTION,
            "approximateNote": india_boundaries.APPROXIMATE_NOTE,
            "land": "Coast and land border classified with Natural Earth land (public domain).",
        },
        "files": files,
        "validation": "pass",
    }


def run(root: Path) -> tuple[dict[str, Any], Path, Path | None]:
    bundle, inputs = build(root)
    report = validate(bundle)
    folder = root / "web" / f"{BUNDLE_ID}@{VERSION}"
    published: Path | None = None
    manifest = _manifest(bundle, inputs)
    if report["result"] == "pass":
        for name, data in bundle.files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f"{path.name}.tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
        write_json(folder / "manifest.json", manifest)
        published = folder
    digest = manifest["files"]["geo.topo.json"]["sha256"]
    _, md_path = write_report(report, root / "reports" / BUNDLE_ID, BUNDLE_ID, digest)
    return report, md_path, published
