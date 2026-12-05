from pathlib import Path

import pytest
from typer.testing import CliRunner

from popmap.cli import app

runner = CliRunner()


def test_help_renders_for_every_command() -> None:
    for args in ([], ["--help"], ["fetch", "--help"], ["version"]):
        result = runner.invoke(app, args)
        assert result.exception is None or isinstance(result.exception, SystemExit), args
        assert "Traceback" not in result.output, args


def test_fetch_requires_a_data_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("POP_MAP_DATA", raising=False)
    result = runner.invoke(app, ["fetch", "census-in-a02"])
    assert result.exit_code == 2
    assert "POP_MAP_DATA" in result.output


def test_fetch_rejects_unknown_sources_and_empty_selections(tmp_path: Path) -> None:
    assert runner.invoke(app, ["fetch", "nope", "--data-dir", str(tmp_path)]).exit_code == 2
    result = runner.invoke(
        app, ["fetch", "census-in-a02", "--data-dir", str(tmp_path), "--only", "99"]
    )
    assert result.exit_code == 2


def test_kind_is_rejected_for_sources_without_kinds(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["fetch", "datameet-in-maps", "--data-dir", str(tmp_path), "--kind", "pdf"]
    )
    assert result.exit_code == 2
    assert "--kind does not apply" in result.output


def test_only_is_rejected_for_a_single_file_source(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["fetch", "census-in-a01", "--data-dir", str(tmp_path), "--only", "18"]
    )
    assert result.exit_code == 2
    assert "--only does not apply" in result.output


def test_extract_and_validate_list_the_sources_they_support(tmp_path: Path) -> None:
    for command in ("extract", "validate"):
        result = runner.invoke(app, [command, "datameet-in-maps", "--data-dir", str(tmp_path)])
        assert result.exit_code == 2
        assert "census-in-a02" in result.output and "census-in-a01" in result.output
