# Map label glyphs

Signed-distance-field glyphs (MapLibre "PBF glyphs") for the map's labels, served at
`/glyphs/{fontstack}/{range}.pbf`.

- **Source:** [protomaps/basemaps-assets](https://github.com/protomaps/basemaps-assets), commit
  `028c18f713baecad011301ff7a69acc39bcc2ae7`, files `fonts/<font>/<range>.pbf`. Every file here
  is byte-identical to that commit (checked 2026-12-09).
- **Licence:** the fonts are Noto Sans, under the SIL Open Font License 1.1 (`OFL.txt`, from
  `fonts/OFL.txt` at the same commit).

## Which ranges, and why

| Font              | Used for                                               | Ranges                                                                        |
| ----------------- | ------------------------------------------------------ | ----------------------------------------------------------------------------- |
| Noto Sans Medium  | state and district names (from the census bundle)      | 0-255                                                                         |
| Noto Sans Regular | town names (OpenStreetMap `name:en`, from the basemap) | 0-255, 256-511, 512-767, 768-1023, 1024-1279, 3584-3839, 7680-7935, 8192-8447 |

- State and district names are plain ASCII. `scripts/sync-data.mjs` refuses a bundle whose names
  need a range that is not here.
- The town-name ranges come from `scripts/glyph-ranges.py`, run on the basemap extract
  `south-asia-z10-20261208.pmtiles` (zooms 0–10). Rerun it whenever the basemap changes.
  - A few `name:en` tags hold Devanagari or Urdu text, which MapLibre cannot shape.
  - The style hides those labels (`is-supported-script`), so their ranges are not needed.
