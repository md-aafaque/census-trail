# popmap pipeline

Turns official population sources into validated, provenance-tracked data for pop-map.

Stages: **fetch** → **extract** → correct → **validate** → harmonise → derive → publish.
The stages in bold exist so far.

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
uv run popmap extract census-in-a02            # -> staged/census-in-a02/
uv run popmap validate census-in-a02           # -> reports/census-in-a02/validation.{json,md}

uv run popmap fetch census-in-a01              # 2011 areas (Table A-1), then extract + validate
uv run popmap fetch datameet-in-maps           # boundary candidates, pinned to one commit
uv run popmap fetch datameet-in-maps --only districts-2011
```

| Source                | What                                                               | Stages                    |
| --------------------- | ------------------------------------------------------------------ | ------------------------- |
| `census-in-a02`       | Census of India 2011, Table A-02: population 1901–2011, 2011 areas | fetch, extract, validate  |
| `census-in-a01`       | Census of India 2011, Table A-1: households, population and area   | fetch, extract, validate  |
| `datameet-in-maps`    | DataMeet India maps: 2011 districts, India outline, disputed areas | fetch                     |

`fetch` tries the official host first. If it cannot be reached it falls back to a
byte-exact Internet Archive capture of the official URL. Every file is checked by its
content (not its name), written read-only, and recorded in
`$POP_MAP_DATA/raw/<source-id>/manifest.json` with its official URL, retrieval route,
archive capture, retrieval time, SHA-256 and size. Raw files are never replaced: a rerun
only re-verifies them.

`extract` re-checks every raw file against the manifest, then parses it. Each staged value
keeps its status (`value`, `not-available`, `not-applicable`), any footnote marker, the raw
cell text and the file, sheet and row it came from. The parser fails on any layout it does
not recognise.

`validate` runs the checks (sex sums, rural + urban, district and state totals, duplicate
figures, published growth and density, coverage, and agreement between sources). A mismatch
passes only if the source's `explained.toml` documents that exact difference with its reason,
usually a note printed under the source table. Validating `census-in-a01` also compares its
2011 population with `census-in-a02`, so extract that first. The report records the code
version (marked `-dirty` if there are uncommitted changes) and the SHA-256 of the staged
table it checked.

## Checks

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```
