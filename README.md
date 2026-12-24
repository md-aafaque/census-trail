# Census Trail

An interactive atlas of India's population at every census from 1901 to 2011. It covers 640
districts, 35 states and union territories, and the whole country, and every figure can be traced
to the census table, row and column it came from.

![Map of India with each district coloured by population density in 2011, a legend, and a timeline of the 12 censuses](.github/images/density-2011.png)

> **Live site:** <https://census-trail.vercel.app>. Please read the [limitations](#limitations) before
> using its maps or figures.

## What it does

- **Map and timeline.** Population, density, growth and sex ratio at each of the 12 censuses, with
  a timeline that plays through them.
- **A source for every figure.** Select ⓘ beside a number to see the calculation, the census table,
  the row and the column, with a link to the census file and, if one was used, its archived copy.
- **Comparison.** Any two censuses as one map of change, or side by side with a divider to drag.
  Pin places to compare their charts.
- **Gaps and estimates in plain sight.** Dots mark figures the census office estimated, and
  hatching marks places without a figure. Values between censuses are optional and labelled, and
  none are worked out across the influenza pandemic of 1918 or Partition in 1947.
- **Also:** a table of all districts, search, light and dark themes, a phone layout, keyboard
  control, and links that reopen the same view.

| Where a figure comes from                                                                                                                                                                       | 1951 and 2011 side by side                                                                                                                     | On a phone                                                                                                                  |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| <img src=".github/images/figure-source.png" height="225" alt="Pune's density, 602.79 persons per km², shown as 9,429,408 persons divided by 15,643 km², with the census table and row of each"> | <img src=".github/images/side-by-side.png" height="225" alt="Population density in 1951 on the left half of the map and in 2011 on the right"> | <img src=".github/images/phone-dark.png" height="225" alt="Pune's figures and density chart on a phone, in the dark theme"> |

## Run it locally

You need [Node.js 24](https://nodejs.org), [pnpm 10](https://pnpm.io/installation) and
[uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python 3.13 itself.
The data is not in this repository, so the first run downloads the sources (57 MB, about four
minutes) and builds the data (about a minute and a half).

**1. Install the packages and make a folder for the data**, outside this repository. Give its full
path.

```sh
pnpm install
mkdir /full/path/to/census-trail-data
export POP_MAP_DATA="/full/path/to/census-trail-data"
```

In PowerShell, the last line is `$env:POP_MAP_DATA = "C:\full\path\to\census-trail-data"`.
`POP_MAP_DATA` and the Python package `popmap` keep the project's earlier name, pop-map.

**2. Download the sources and build the data.** Each command checks its work and stops if something
is wrong.

```sh
pnpm pipeline fetch census-in-a02
pnpm pipeline fetch census-in-a01
pnpm pipeline fetch datameet-in-maps
pnpm pipeline fetch natural-earth
pnpm pipeline extract census-in-a02
pnpm pipeline extract census-in-a01
pnpm pipeline validate census-in-a02
pnpm pipeline validate census-in-a01
pnpm pipeline derive india-population
pnpm pipeline derive india-boundaries-c2011
pnpm pipeline bundle india-web
```

**3. Copy the data into the app and start it.**

```sh
pnpm --filter web data:sync --without-basemap
pnpm dev
```

Then open <http://localhost:3000>. `--without-basemap` leaves out the background map, the land and
town names around the districts, because it is a separate 179 MB download. The browser console then
reports two missing files, which is expected.
[Adding the background map](pipeline/README.md#background-map) takes a few more commands.

`pnpm build` makes the finished site in `apps/web/out`: plain files that any static host can serve.
`pnpm --filter web start` serves them on this computer.

## How it works

```mermaid
flowchart LR
  census["Census of India 2011<br>37 workbooks"] --> fetch
  maps["DataMeet, Natural Earth<br>boundaries"] --> fetch
  osm["OpenStreetMap<br>via Protomaps"] --> bundle
  subgraph pipeline["pipeline (Python)"]
    fetch --> extract --> validate --> derive --> bundle
  end
  bundle -->|"static files"| site["apps/web<br>Next.js, MapLibre"]
```

| Folder                   | What it holds                                                                |
| ------------------------ | ---------------------------------------------------------------------------- |
| [`pipeline`](pipeline)   | The data pipeline: Python 3.13, Polars, GeoPandas and Shapely                |
| [`apps/web`](apps/web)   | The site: Next.js 16, React 19, TypeScript, Tailwind CSS 4 and MapLibre GL 6 |
| [`contracts`](contracts) | Test values that the pipeline and the site must decode the same way          |

**The pipeline**

- **fetch** downloads each file once, from the official site or, if that cannot be reached, an exact
  Internet Archive copy. It records the address and SHA-256, and the file is never edited.
- **extract** reads the workbooks and keeps the file, sheet and row of every value. It stops at any
  layout it does not recognise.
- **validate** checks that males and females add up to persons, districts to states and states to
  India, and that recalculated growth and density match the printed figures. A mismatch stops the
  build unless its exact size and reason are on record.
- **derive** works out density, sex ratio and growth, and prepares the district shapes.
- **bundle** packs what the browser loads (3.6 MB), then decodes every value again and compares it
  with the original, and the drawn border with the Survey of India's outline.

**The site**

- It is static: no server code, database, login or outside service when it runs. The view is kept in
  the address bar, and the theme in the browser's local storage.
- It draws coarse shapes first and swaps in the detailed ones. On simulated 4G with a slowed
  processor, a first visit shows the finished map in about 3.2 seconds (a local production build).

## Checks

```sh
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm pipeline:check
```

Two more run in the installed Chrome against a production build, started with
`pnpm --filter web start -p 3418`. Outside Windows, set `CHROME_PATH` and `GPU_ANGLE`.

```sh
pnpm --filter web a11y http://localhost:3418       # accessibility, the map's credit, the top bar
pnpm --filter web measure http://localhost:3418    # first load on simulated 4G
```

## Limitations

- **Outlines are approximate.** They come from a community map, not the Survey of India, and some
  districts differ noticeably from their census area. They do not settle where any border lies. No
  figure uses the area of a drawn shape.
- **Three districts are corrected** with a copy of the Survey of India's outline, whose date is not
  known. Kachchh follows the border along Sir Creek. Koch Bihar leaves out four former enclaves in
  Bangladesh, exchanged in 2015. Lakshadweep leaves out four reefs that are mostly under water. A
  check keeps the whole drawn border within 4 km of that outline.
- **Every year is shown on the districts of 2011**, as the census office recalculated them. States
  and districts created since then, such as Telangana, are not shown.
- **The latest census is 2011.** Values between censuses are this project's own estimates.
- **Four measures only:** population, density, growth and sex ratio.
- **Not yet tried on a real phone.** It has been tested in Chrome at phone, tablet and desktop sizes.
- **English only.**

## Data and credits

Census Trail is an independent project. It is not connected with the census office.

| Source                                                                                                                               | Used for                                                         | Terms                                                                                                                                         |
| ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| [Census of India 2011](https://censusindia.gov.in), Tables A-1 and A-2, Office of the Registrar General & Census Commissioner, India | Every count and area                                             | Reuse not yet confirmed with the census office                                                                                                |
| [DataMeet India maps](https://github.com/datameet/maps)                                                                              | District outlines and hatched areas                              | [CC BY 2.5 India](https://creativecommons.org/licenses/by/2.5/in/)                                                                            |
| LSIB, US Department of State, from DataMeet's copy                                                                                   | The extent of Aksai Chin                                         | Public domain, according to DataMeet                                                                                                          |
| Survey of India outline, from DataMeet's copy                                                                                        | The three corrections above, and checking the rest of the border | [Free to display](https://onlinemaps.surveyofindia.gov.in/GeospatialGuidelines.aspx), under clause xiii of India's 2021 geospatial guidelines |
| [Natural Earth](https://www.naturalearthdata.com)                                                                                    | Telling land border from coast, and finding the Line of Control  | Public domain                                                                                                                                 |
| © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via [Protomaps](https://protomaps.com)                      | Background map                                                   | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)                                                                                    |
| Noto Sans and Source Serif 4                                                                                                         | Text and map labels                                              | SIL Open Font License 1.1                                                                                                                     |

## Licence

The code has no licence yet, so all rights are reserved until one is added. The data and fonts keep
the terms above.

Some comments in the code cite numbers such as ADR-0013, F-06 or KI-018. They refer to private design
notes that are not in this repository.
