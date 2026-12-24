/**
 * The map style. The basemap (Protomaps, from OpenStreetMap) contributes only land, water and
 * town labels: its boundaries layer is never drawn, and neither are region or country labels
 * (ADR-0004). Every border on the map comes from our own geometry. Colours are the design tokens.
 */
import type { FilterSpecification, LayerSpecification, StyleSpecification } from "maplibre-gl";
import { palette, type Theme } from "@/design/palette";
import type { FeatureCollection } from "geojson";
import type { MapGeometry } from "./geometry";

/** South Asia in detail (zoom 6–10), and a wider area at low zoom so a wide screen shows real land and sea. */
export const BASEMAP_URL = "pmtiles:///data/basemap/south-asia.pmtiles";
export const BASEMAP_WIDE_URL = "pmtiles:///data/basemap/wide.pmtiles";
export const BASEMAP_SPLIT_ZOOM = 6;
export const GLYPHS_URL = "/glyphs/{fontstack}/{range}.pbf";
/** India with its claims (the bundle's bounding box), for the camera before the shapes arrive. */
export const INDIA_BOUNDS: [number, number, number, number] = [68.19, 6.76, 97.42, 37.08];
const NOTHING: FeatureCollection = { type: "FeatureCollection", features: [] };
export const YEAR_FADE_MS = 450;

/** Map sources drawn from the bundle's shapes, and the part of MapGeometry each one shows. */
export const GEOMETRY_SOURCES = [
  ["units", "units"],
  ["district-lines", "districtLines"],
  ["state-lines", "stateLines"],
  ["claim-limit", "claimLimit"],
  ["coast", "coast"],
  ["land-border", "landBorder"],
  ["claimed-border", "claimedBorder"],
  ["control", "control"],
] as const satisfies readonly (readonly [string, keyof MapGeometry])[];

export const BASEMAP_ATTRIBUTION =
  '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors · <a href="https://protomaps.com" target="_blank" rel="noopener">Protomaps</a>';

/** Every paint property that depends on the theme, by layer. Used at creation and on theme change. */
export function themePaint(theme: Theme): Record<string, Record<string, unknown>> {
  const { ui, map } = palette[theme];
  return {
    background: { "background-color": map.water },
    earth: { "fill-color": map.land },
    water: { "fill-color": map.water },
    "earth-wide": { "fill-color": map.land },
    "water-wide": { "fill-color": map.water },
    "district-lines": { "line-color": ui.surface },
    "state-lines": { "line-color": ui.ink2 },
    "claim-limit": { "line-color": ui.ink2 },
    coast: { "line-color": ui.lineStrong },
    "land-border": { "line-color": ui.ink },
    "claimed-border-official": { "line-color": ui.ink },
    "claimed-border-control": { "line-color": ui.ink2 },
    "control-lines": { "line-color": ui.ink },
    "control-labels": { "text-color": ui.ink2, "text-halo-color": ui.surface },
    symbols: { "circle-color": map.symbol, "circle-stroke-color": ui.surface },
    hover: { "line-color": ui.ink },
    "select-halo": { "line-color": ui.surface },
    select: { "line-color": ui.ink },
    places: { "text-color": ui.ink2, "text-halo-color": ui.surface },
    "state-labels": { "text-color": ui.ink, "text-halo-color": ui.surface },
    "district-labels": { "text-color": ui.ink, "text-halo-color": ui.surface },
  };
}

const byState = (key: string, on: number, off = 0) => [
  "case",
  ["boolean", ["feature-state", key], false],
  on,
  off,
];

const patternOpacity = (name: string) => ["case", ["==", ["feature-state", "pat"], name], 1, 0];

/** The style; with no geometry yet, our sources start empty and the basemap loads alone. */
export function buildStyle(theme: Theme, geometry: MapGeometry | null): StyleSpecification {
  const p = themePaint(theme);
  const { map } = palette[theme];
  const unitsFill = (key: "c0" | "c1", opacity: number): LayerSpecification => ({
    id: key === "c0" ? "units-a" : "units-b",
    type: "fill",
    source: "units",
    paint: {
      "fill-color": ["to-color", ["coalesce", ["feature-state", key], map.noFigure]],
      "fill-opacity": opacity,
      "fill-opacity-transition": { duration: YEAR_FADE_MS, delay: 0 },
      "fill-antialias": false,
    },
  });
  const pattern = (id: string, image: string): LayerSpecification => ({
    id,
    type: "fill",
    source: "units",
    paint: { "fill-pattern": image, "fill-opacity": patternOpacity(image) as never },
  });
  const locality: FilterSpecification = [
    "all",
    ["==", ["get", "kind"], "locality"],
    ["has", "name:en"],
    ["<=", ["get", "min_zoom"], ["zoom"]],
    // A few English names are in a script MapLibre cannot shape: better no label than a garbled one.
    ["is-supported-script", ["get", "name:en"]],
  ];

  const layers: LayerSpecification[] = [
    { id: "background", type: "background", paint: p.background as never },
    {
      id: "earth-wide",
      type: "fill",
      source: "basemap-wide",
      "source-layer": "earth",
      maxzoom: BASEMAP_SPLIT_ZOOM,
      paint: p["earth-wide"] as never,
    },
    {
      id: "water-wide",
      type: "fill",
      source: "basemap-wide",
      "source-layer": "water",
      maxzoom: BASEMAP_SPLIT_ZOOM,
      paint: p["water-wide"] as never,
    },
    {
      id: "earth",
      type: "fill",
      source: "basemap",
      "source-layer": "earth",
      minzoom: BASEMAP_SPLIT_ZOOM,
      paint: p.earth as never,
    },
    {
      id: "water",
      type: "fill",
      source: "basemap",
      "source-layer": "water",
      minzoom: BASEMAP_SPLIT_ZOOM,
      paint: p.water as never,
    },
    unitsFill("c0", 1),
    unitsFill("c1", 0),
    pattern("pattern-hatch", "hatch"),
    pattern("pattern-dots-dark", "dots-dark"),
    pattern("pattern-dots-light", "dots-light"),
    {
      id: "district-lines",
      type: "line",
      source: "district-lines",
      paint: { ...p["district-lines"], "line-width": 0.5, "line-opacity": 0.7 } as never,
    },
    {
      id: "state-lines",
      type: "line",
      source: "state-lines",
      layout: { "line-join": "round" },
      paint: { ...p["state-lines"], "line-width": 0.9, "line-opacity": 0.55 } as never,
    },
    {
      id: "claim-limit",
      type: "line",
      source: "claim-limit",
      paint: { ...p["claim-limit"], "line-width": 1.1, "line-dasharray": [4, 3] } as never,
    },
    {
      id: "coast",
      type: "line",
      source: "coast",
      layout: { "line-join": "round" },
      paint: { ...p.coast, "line-width": 0.6 } as never,
    },
    {
      id: "land-border",
      type: "line",
      source: "land-border",
      layout: { "line-join": "round" },
      paint: { ...p["land-border"], "line-width": 1.3 } as never,
    },
    // F-06 worldviews (ADR-0004). India's official view: the claimed border is India's border,
    // the lines of control are the dashed limit of enumeration. "Lines of control": the lines
    // of control are drawn as the border in practice, the claimed border dashed.
    {
      id: "claimed-border-official",
      type: "line",
      source: "claimed-border",
      layout: { "line-join": "round" },
      paint: { ...p["claimed-border-official"], "line-width": 1.3 } as never,
    },
    {
      id: "claimed-border-control",
      type: "line",
      source: "claimed-border",
      layout: { "line-join": "round", visibility: "none" },
      paint: {
        ...p["claimed-border-control"],
        "line-width": 1,
        "line-dasharray": [2, 2],
      } as never,
    },
    {
      id: "control-lines",
      type: "line",
      source: "control",
      layout: { "line-join": "round", visibility: "none" },
      paint: { ...p["control-lines"], "line-width": 1.3 } as never,
    },
    {
      id: "symbols",
      type: "circle",
      source: "symbols",
      layout: { "circle-sort-key": ["-", ["get", "r"]], visibility: "none" },
      paint: {
        ...p.symbols,
        "circle-radius": ["get", "r"],
        "circle-opacity": 0.72,
        "circle-stroke-width": 0.75,
      } as never,
    },
    {
      id: "hover",
      type: "line",
      source: "units",
      paint: { ...p.hover, "line-width": 1.6, "line-opacity": byState("hover", 1) } as never,
    },
    {
      id: "select-halo",
      type: "line",
      source: "units",
      paint: {
        ...p["select-halo"],
        "line-width": 5,
        "line-opacity": byState("selected", 1),
      } as never,
    },
    {
      id: "select",
      type: "line",
      source: "units",
      paint: { ...p.select, "line-width": 2.5, "line-opacity": byState("selected", 1) } as never,
    },
    {
      id: "places",
      type: "symbol",
      source: "basemap",
      "source-layer": "places",
      minzoom: 5.5,
      filter: locality,
      // Towns: a ring and a smaller, quieter name, so they never read as district names.
      layout: {
        "icon-image": "town",
        "text-field": ["get", "name:en"],
        "text-font": ["Noto Sans Regular"],
        "text-size": 11,
        "text-max-width": 8,
        "text-variable-anchor": ["left", "right", "top", "bottom"],
        "text-radial-offset": 0.55,
        "text-justify": "auto",
        "symbol-sort-key": ["get", "sort_key"],
      },
      paint: { ...p.places, "text-halo-width": 1.5 } as never,
    },
    {
      id: "state-labels",
      type: "symbol",
      source: "labels",
      minzoom: 3.5,
      maxzoom: 7,
      // Small states and territories are labelled only once zoomed in.
      filter: [
        "all",
        ["==", ["get", "level"], "state"],
        ["any", [">=", ["get", "area"], 15000], [">=", ["zoom"], 5.5]],
      ],
      layout: {
        "text-field": ["upcase", ["get", "name"]],
        "text-font": ["Noto Sans Medium"],
        "text-size": 11,
        "text-letter-spacing": 0.08,
        "text-max-width": 7,
        "symbol-sort-key": ["-", ["get", "area"]],
      },
      paint: { ...p["state-labels"], "text-halo-width": 2.5, "text-opacity": 0.9 } as never,
    },
    {
      id: "control-labels",
      type: "symbol",
      source: "control",
      minzoom: 4.5,
      layout: {
        "symbol-placement": "line",
        "text-field": [
          "match",
          ["get", "kind"],
          "loc",
          "Line of Control (approximate)",
          "Line of Actual Control (approximate)",
        ],
        "text-font": ["Noto Sans Regular"],
        "text-size": 11,
        "symbol-spacing": 400,
      },
      paint: { ...p["control-labels"], "text-halo-width": 1.5 } as never,
    },
    {
      id: "district-labels",
      type: "symbol",
      source: "labels",
      minzoom: 6.5,
      filter: ["==", ["get", "level"], "district"],
      layout: {
        "text-field": ["get", "name"],
        "text-font": ["Noto Sans Medium"],
        "text-size": 12,
        "text-max-width": 8,
        "symbol-sort-key": ["-", ["get", "area"]],
      },
      paint: { ...p["district-labels"], "text-halo-width": 2 } as never,
    },
  ];

  return {
    version: 8,
    glyphs: GLYPHS_URL,
    sources: {
      "basemap-wide": { type: "vector", url: BASEMAP_WIDE_URL, attribution: BASEMAP_ATTRIBUTION },
      // Both carry the credit: only sources drawn at the current zoom are credited.
      basemap: { type: "vector", url: BASEMAP_URL, attribution: BASEMAP_ATTRIBUTION },
      ...Object.fromEntries(
        GEOMETRY_SOURCES.map(([source, key]) => [
          source,
          { type: "geojson", data: geometry?.[key] ?? NOTHING, tolerance: 0.2 },
        ]),
      ),
      symbols: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
      labels: { type: "geojson", data: geometry?.labels ?? NOTHING },
    },
    layers,
  };
}
