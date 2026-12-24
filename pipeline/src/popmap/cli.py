"""Command-line entry point: `popmap <command>`."""

from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import polars as pl
import typer

from popmap import __version__
from popmap.bundles import basemap, india_web
from popmap.bundles.basemap.publish import run as bundle_basemap
from popmap.bundles.india_web.publish import run as bundle_india_web
from popmap.config import (
    DATA_ENV_VAR,
    ConfigError,
    raw_dir,
    reports_dir,
    resolve_data_root,
    staged_dir,
)
from popmap.datasets import india_boundaries, india_population
from popmap.datasets.india_boundaries.publish import run as derive_india_boundaries
from popmap.datasets.india_population.publish import run as derive_india_population
from popmap.fetch import FileSpec, IntegrityError, fetch_files
from popmap.hashing import sha256_file
from popmap.http import make_client
from popmap.report import write_report
from popmap.sources import census_in_a01, census_in_a02, datameet_in_maps, natural_earth
from popmap.sources.census_in_a01.stage import stage as stage_a01
from popmap.sources.census_in_a01.validate import validate as validate_a01
from popmap.sources.census_in_a02.stage import stage as stage_a02
from popmap.sources.census_in_a02.validate import validate as validate_a02
from popmap.staging import StageError

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Census Trail data pipeline.")

A02, A01, MAPS = census_in_a02.SOURCE_ID, census_in_a01.SOURCE_ID, datameet_in_maps.SOURCE_ID
NE = natural_earth.SOURCE_ID
FETCHABLE = (A02, A01, MAPS, NE)
STAGERS: dict[str, Callable[[Path, Path], dict[str, object]]] = {A02: stage_a02, A01: stage_a01}


class FileKind(StrEnum):
    spreadsheet = "spreadsheet"
    pdf = "pdf"


DataDir = Annotated[
    Path | None,
    typer.Option("--data-dir", envvar=DATA_ENV_VAR, help="Data root (default: $POP_MAP_DATA)."),
]
SourceArg = Annotated[str, typer.Argument(help=f"Source ID: one of {', '.join(FETCHABLE)}.")]


def _fail(message: str, code: int = 2) -> typer.Exit:
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(code)


def _data_root(data_dir: Path | None) -> Path:
    try:
        return resolve_data_root(data_dir)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc


@app.callback()
def main() -> None:
    """Census Trail data pipeline: fetch, extract, validate and publish."""


@app.command()
def version() -> None:
    """Print the pipeline version."""
    typer.echo(__version__)


def _specs(source: str, only: list[str] | None, kind: list[FileKind] | None) -> list[FileSpec]:
    if kind is not None and source != A02:
        raise _fail(f"--kind does not apply to {source}")
    if source == A01:
        if only is not None:
            raise _fail(f"--only does not apply to {source}: it is a single file")
        return census_in_a01.file_specs()
    if source == MAPS:
        return datameet_in_maps.file_specs(codes=only)
    if source == NE:
        return natural_earth.file_specs(codes=only)
    kinds = None if kind is None else {item.value for item in kind}
    return census_in_a02.file_specs(census_in_a02.load_catalog(), codes=only, kinds=kinds)


@app.command()
def fetch(
    source: SourceArg,
    data_dir: DataDir = None,
    only: Annotated[
        list[str] | None,
        typer.Option(
            "--only",
            help="Entry to fetch (repeatable): a census code such as 18 for census-in-a02, "
            "or a group such as districts-2011 for datameet-in-maps.",
        ),
    ] = None,
    kind: Annotated[
        list[FileKind] | None,
        typer.Option("--kind", help="census-in-a02 only: file kind (repeatable). Default: all."),
    ] = None,
) -> None:
    """Download a source's files into raw/<source-id>/ and record them in its manifest."""
    if source not in FETCHABLE:
        raise _fail(f"unknown source {source!r}")
    specs = _specs(source, only, kind)
    root = _data_root(data_dir)
    if not specs:
        raise _fail("nothing matches --only/--kind")

    folder = raw_dir(root, source)
    try:
        with make_client() as client:
            outcomes = fetch_files(specs, folder, source, client)
    except IntegrityError as exc:
        typer.echo(f"integrity error: {exc}", err=True)
        raise typer.Exit(3) from exc

    for outcome in outcomes:
        typer.echo(f"{outcome.status:<10} {outcome.key:<28} {outcome.detail}")
    missing = [outcome for outcome in outcomes if outcome.status == "missing"]
    typer.echo(f"{len(outcomes) - len(missing)}/{len(outcomes)} files present in {folder}")
    if missing:
        raise typer.Exit(1)


@app.command()
def extract(source: SourceArg, data_dir: DataDir = None) -> None:
    """Parse a source's raw files into staged/<source-id>/ (rows.parquet, notes, summary)."""
    stager = STAGERS.get(source)
    if stager is None:
        raise _fail(f"no extract stage for {source!r}; available: {', '.join(STAGERS)}")
    root = _data_root(data_dir)
    try:
        summary = stager(raw_dir(root, source), staged_dir(root, source))
    except StageError as exc:
        typer.echo(f"extract error: {exc}", err=True)
        raise typer.Exit(3) from exc
    detail = ", ".join(
        f"{key} {value}" for key, value in summary.items() if key in ("rows", "areas", "warnings")
    )
    typer.echo(f"{detail} -> {staged_dir(root, source)}")


def _run_validation(source: str, root: Path, rows: pl.DataFrame) -> dict[str, Any]:
    if source == A02:
        return validate_a02(rows)
    a02_rows = staged_dir(root, A02) / "rows.parquet"
    return validate_a01(rows, pl.read_parquet(a02_rows) if a02_rows.is_file() else None)


@app.command()
def validate(source: SourceArg, data_dir: DataDir = None) -> None:
    """Run the V-xxx checks on a source's staged table and write a report."""
    if source not in STAGERS:
        raise _fail(f"no validation for {source!r}; available: {', '.join(STAGERS)}")
    root = _data_root(data_dir)
    rows_path = staged_dir(root, source) / "rows.parquet"
    if not rows_path.is_file():
        raise _fail(f"{rows_path} not found; run extract first")
    report = _run_validation(source, root, pl.read_parquet(rows_path))
    paths = write_report(report, reports_dir(root, source), source, sha256_file(rows_path))
    typer.echo(
        f"{report['result']}: {report['unexplained_findings']} unexplained findings, "
        f"{len(report['stale_explanations'])} stale explanations -> {paths[1]}"
    )
    if report["result"] != "pass":
        raise typer.Exit(1)


@app.command()
def derive(
    dataset: Annotated[
        str, typer.Argument(help="Dataset ID: india-population or india-boundaries-c2011.")
    ],
    data_dir: DataDir = None,
) -> None:
    """Build a dataset from staged sources, check it, and publish it if the checks pass."""
    builders = {
        india_population.DATASET_ID: derive_india_population,
        india_boundaries.DATASET_ID: derive_india_boundaries,
    }
    builder = builders.get(dataset)
    if builder is None:
        raise _fail(f"unknown dataset {dataset!r}; available: {', '.join(builders)}")
    root = _data_root(data_dir)
    try:
        report, md_path, published = builder(root)
    except StageError as exc:
        raise _fail(str(exc), 3) from exc
    typer.echo(
        f"{report['result']}: {report['unexplained_findings']} unexplained findings, "
        f"{len(report['stale_explanations'])} stale explanations -> {md_path}"
    )
    if published is None:
        typer.echo("not published: fix the findings first", err=True)
        raise typer.Exit(1)
    typer.echo(f"published -> {published}")


@app.command()
def bundle(
    name: Annotated[str, typer.Argument(help="Bundle ID: india-web or basemap.")],
    data_dir: DataDir = None,
) -> None:
    """Build what the web app loads, check it, and write it if the checks pass."""
    builders = {india_web.BUNDLE_ID: bundle_india_web, basemap.BUNDLE_ID: bundle_basemap}
    builder = builders.get(name)
    if builder is None:
        raise _fail(f"unknown bundle {name!r}; available: {', '.join(builders)}")
    root = _data_root(data_dir)
    try:
        report, md_path, written = builder(root)
    except StageError as exc:
        raise _fail(str(exc), 3) from exc
    typer.echo(
        f"{report['result']}: {report['unexplained_findings']} unexplained findings, "
        f"{len(report['stale_explanations'])} stale explanations -> {md_path}"
    )
    if written is None:
        typer.echo("not written: fix the findings first", err=True)
        raise typer.Exit(1)
    typer.echo(f"written -> {written}")
