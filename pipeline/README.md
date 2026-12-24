# Data pipeline

Turns census tables and boundary files into the data the Census Trail site loads, with a recorded
source for every value. The [main README](../README.md#run-it-locally) lists the commands that build
everything, in order:

**fetch → extract → validate → derive → bundle**

Run a command from the repository root with `pnpm pipeline <command>`, or from this folder with
`uv run popmap <command>`. Data lives outside the repository, in the folder that `POP_MAP_DATA` (or
`--data-dir`) names. The folder must exist.

## Sources

| ID | What | Commands |
| --- | --- | --- |
| `census-in-a02` | Census of India 2011, Table A-2: population 1901–2011, on 2011 areas | fetch, extract, validate |
| `census-in-a01` | Census of India 2011, Table A-1: households, population and area | fetch, extract, validate |
| `datameet-in-maps` | DataMeet India maps: 2011 districts, outline and disputed areas, pinned to one commit | fetch |
| `natural-earth` | Natural Earth 5.1.1: land and boundary lines | fetch |

`fetch` tries the official host first. If it cannot be reached it falls back to a
byte-exact Internet Archive capture of the official URL. Every file is checked by its
content (not its name), written read-only, and recorded in
`$POP_MAP_DATA/raw/<source-id>/manifest.json` with its official URL, retrieval route,
archive capture, retrieval time, SHA-256 and size. Raw files are never replaced: a rerun
only re-verifies them. To fetch part of a source:

```sh
pnpm pipeline fetch census-in-a02 --only 18 --kind spreadsheet   # one state, by Census 2011 code
pnpm pipeline fetch datameet-in-maps --only districts-2011
```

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

## Datasets and bundles

| Command | Reads | Writes |
| --- | --- | --- |
| `derive india-population` | both census tables | `published/india-population@…`: counts, density, sex ratio and growth |
| `derive india-boundaries-c2011` | DataMeet's shapes, `india-population` | `published/india-boundaries-c2011@…`: districts, states and claimed areas |
| `bundle india-web` | both datasets, Natural Earth | `web/india-web@…`: everything the site loads except the background map |
| `bundle basemap` | two Protomaps extracts (below) | `web/basemap@…`: the background map |

Each command checks its result, writes a report to `reports/`, and publishes only if every check
passes. The folder name ends in the version, set by `VERSION` in the module. Raise it whenever the
output changes, and for the two bundles also in `apps/web/scripts/sync-data.mjs`, which copies them
into the site.

## Background map

The land, water and town names around the districts are OpenStreetMap data, cut by hand from a
[Protomaps daily build](https://docs.protomaps.com/basemaps/downloads) with the
[`pmtiles`](https://docs.protomaps.com/pmtiles/cli) tool. Protomaps deletes old builds, so use a
recent date. In `$POP_MAP_DATA/raw/protomaps-basemap/`:

```sh
pmtiles extract https://build.protomaps.com/YYYYMMDD.pmtiles south-asia-z10.pmtiles --bbox=60,2,100,40 --maxzoom=10
pmtiles extract https://build.protomaps.com/YYYYMMDD.pmtiles wide-z6.pmtiles --bbox=20,-25,150,58 --maxzoom=6
```

Describe both files in `basemap.json`, in the same folder. `pmtiles show wide-z6.pmtiles --metadata`
prints the version and the replication time.

```json
{
  "build": "https://build.protomaps.com/YYYYMMDD.pmtiles",
  "basemap_version": "4.15.2",
  "osm_replication_time": "2026-12-23T04:00:00Z",
  "licence": "ODbL 1.0 (OpenStreetMap data); attribution: © OpenStreetMap contributors",
  "files": [
    { "file": "south-asia-z10.pmtiles", "serve_as": "south-asia.pmtiles", "sha256": "…" },
    { "file": "wide-z6.pmtiles", "serve_as": "wide.pmtiles", "sha256": "…" }
  ]
}
```

Then, from the repository root:

```sh
pnpm pipeline bundle basemap     # keeps only the layers the map draws: 179 MB becomes 52 MB
pnpm --filter web data:sync
```

A newer build can hold town names in letters the site has no font for. `apps/web/scripts/glyph-ranges.py`
lists what they need.

## Checks

`pnpm pipeline:check` from the repository root, or here:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```
