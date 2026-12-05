"""Atomic writers for staged outputs, with stable formatting so reruns are byte-identical."""

import json
from pathlib import Path

import polars as pl


def write_json(path: Path, payload: object) -> None:
    temporary = path.with_name(f"{path.name}.tmp")
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def write_parquet(frame: pl.DataFrame, path: Path) -> None:
    temporary = path.with_name(f"{path.name}.tmp")
    frame.write_parquet(temporary)
    temporary.replace(path)


class StageError(RuntimeError):
    """The raw inputs are missing, changed or cannot be extracted."""
