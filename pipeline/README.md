# popmap pipeline

Turns official population sources into validated, provenance-tracked data for pop-map.

Stages: **fetch** → extract → correct → validate → harmonise → derive → publish.
Only `fetch` exists so far.

## Setup

```sh
uv sync                       # Python 3.13 + locked dependencies
export POP_MAP_DATA=/path/to/pop-map-data   # data lives outside the repo
```

## Commands

```sh
uv run popmap fetch census-in-a02              # all files
uv run popmap fetch census-in-a02 --only 18    # one state (Census 2011 code)
uv run popmap fetch census-in-a02 --kind spreadsheet
```

`fetch` tries the official host first. If it cannot be reached it falls back to a
byte-exact Internet Archive capture of the official URL. Every file is checked by its
content (not its name), written read-only, and recorded in
`$POP_MAP_DATA/raw/<source-id>/manifest.json` with its official URL, retrieval route,
archive capture, retrieval time, SHA-256 and size. Raw files are never replaced: a rerun
only re-verifies them.

## Checks

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```
