"""Command-line entry point: `popmap <command>`."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import polars as pl
import typer

from popmap import __version__
from popmap.config import (
    DATA_ENV_VAR,
    ConfigError,
    raw_dir,
    reports_dir,
    resolve_data_root,
    staged_dir,
)
from popmap.fetch import IntegrityError, fetch_files
from popmap.hashing import sha256_file
from popmap.http import make_client
from popmap.sources import census_in_a02, datameet_in_maps
from popmap.sources.census_in_a02.report import write_report
from popmap.sources.census_in_a02.stage import StageError, stage
from popmap.sources.census_in_a02.validate import validate as run_checks

app = typer.Typer(no_args_is_help=True, add_completion=False, help="pop-map data pipeline.")


class FileKind(StrEnum):
    spreadsheet = "spreadsheet"
    pdf = "pdf"


DataDir = Annotated[
    Path | None,
    typer.Option("--data-dir", envvar=DATA_ENV_VAR, help="Data root (default: $POP_MAP_DATA)."),
]


@app.callback()
def main() -> None:
    """pop-map data pipeline: fetch, extract, validate and publish."""


@app.command()
def version() -> None:
    """Print the pipeline version."""
    typer.echo(__version__)


@app.command()
def fetch(
    source: Annotated[str, typer.Argument(help="Source ID, e.g. census-in-a02.")],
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
    if source not in (census_in_a02.SOURCE_ID, datameet_in_maps.SOURCE_ID):
        typer.echo(f"error: unknown source {source!r}", err=True)
        raise typer.Exit(2)
    if kind is not None and source != census_in_a02.SOURCE_ID:
        typer.echo(f"error: --kind does not apply to {source}", err=True)
        raise typer.Exit(2)
    try:
        root = resolve_data_root(data_dir)
    except ConfigError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc

    kinds = None if kind is None else {item.value for item in kind}
    if source == datameet_in_maps.SOURCE_ID:
        specs = datameet_in_maps.file_specs(codes=only)
    else:
        specs = census_in_a02.file_specs(census_in_a02.load_catalog(), codes=only, kinds=kinds)
    if not specs:
        typer.echo("error: nothing matches --only/--kind", err=True)
        raise typer.Exit(2)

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
def extract(
    source: Annotated[str, typer.Argument(help="Source ID, e.g. census-in-a02.")],
    data_dir: DataDir = None,
) -> None:
    """Parse a source's raw files into staged/<source-id>/ (rows.parquet, notes, summary)."""
    if source != census_in_a02.SOURCE_ID:
        typer.echo(f"error: unknown source {source!r}", err=True)
        raise typer.Exit(2)
    try:
        root = resolve_data_root(data_dir)
        summary = stage(raw_dir(root, source), staged_dir(root, source))
    except ConfigError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc
    except StageError as exc:
        typer.echo(f"extract error: {exc}", err=True)
        raise typer.Exit(3) from exc
    typer.echo(
        f"{summary['rows']} rows, {summary['areas']} areas, {summary['warnings']} warnings "
        f"-> {staged_dir(root, source)}"
    )


@app.command()
def validate(
    source: Annotated[str, typer.Argument(help="Source ID, e.g. census-in-a02.")],
    data_dir: DataDir = None,
) -> None:
    """Run the V-xxx checks on a source's staged table and write a report."""
    if source != census_in_a02.SOURCE_ID:
        typer.echo(f"error: unknown source {source!r}", err=True)
        raise typer.Exit(2)
    try:
        root = resolve_data_root(data_dir)
    except ConfigError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc
    rows = staged_dir(root, source) / "rows.parquet"
    if not rows.is_file():
        typer.echo(f"error: {rows} not found; run extract first", err=True)
        raise typer.Exit(2)
    report = run_checks(pl.read_parquet(rows))
    paths = write_report(report, reports_dir(root, source), source, sha256_file(rows))
    typer.echo(
        f"{report['result']}: {report['unexplained_findings']} unexplained findings, "
        f"{len(report['stale_explanations'])} stale explanations -> {paths[1]}"
    )
    if report["result"] != "pass":
        raise typer.Exit(1)
