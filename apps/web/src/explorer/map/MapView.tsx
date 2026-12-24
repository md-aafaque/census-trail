"use client";

/**
 * The map: MapLibre with our own layers (ADR-0015). It starts as soon as it mounts, with the
 * basemap alone; the district shapes arrive later (the overview, then the detail) and are swapped
 * in without touching the colours. Years cross-fade: the new colours fade in on a top layer over
 * the old ones, then settle into the bottom layer. With reduced motion, changes are instant.
 */
import {
  addProtocol,
  Map as MapLibreMap,
  prewarm,
  setWorkerUrl,
  type MapMouseEvent,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FeatureCollection, Point } from "geojson";
import { palette, type Theme } from "@/design/palette";
import type { UnitPaint } from "../paint";
import { CLAIM_BASE, type MapGeometry } from "./geometry";
import { drawMapImage, MAP_IMAGES } from "./images";
import { buildStyle, GEOMETRY_SOURCES, INDIA_BOUNDS, themePaint, YEAR_FADE_MS } from "./style";

export const WORKER_URL = "/vendor/maplibre-gl-worker.mjs";

let globalsReady = false;
function ensureGlobals() {
  if (globalsReady) return;
  setWorkerUrl(WORKER_URL);
  addProtocol("pmtiles", new Protocol().tile);
  // Start MapLibre's workers now, while the data is still arriving, not when the map is made.
  prewarm();
  globalsReady = true;
}

// This module loads only in the browser, and early (ExplorerLoader starts it).
if (typeof window !== "undefined") ensureGlobals();

export interface Padding {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface HoverInfo {
  /** A unit index, or CLAIM_BASE + claim index, or null when the pointer leaves the units. */
  id: number | null;
  x: number;
  y: number;
}

interface Props {
  /** The overview shapes (null until loaded), drawn at national zooms. */
  geometry: MapGeometry | null;
  /** The detailed shapes, once loaded: drawn from DETAIL_ZOOM in. */
  detail?: MapGeometry | null;
  claims: string[];
  theme: Theme;
  /** Each district's colour and pattern: null until the values have loaded. */
  paints: Map<number, UnitPaint> | null;
  symbols: FeatureCollection<Point, { r: number }> | null;
  selected: number | null;
  /** When set, the map flies to these bounds (a place picked in search or the table). */
  focus: { bounds: [number, number, number, number]; key: string } | null;
  maxZoom: number;
  padding: Padding;
  reducedMotion: boolean;
  label: string;
  onHover: (info: HoverInfo) => void;
  onSelect: (id: number | null) => void;
  /** Called once, when the first full view (shapes, colours and basemap) has been drawn. */
  onReady: () => void;
  /**
   * Swipe (F-03): the leading map announces each camera move on `cameraBus` ("camera" events);
   * a following map (`follow`) starts at `camera` and copies every move.
   */
  cameraBus?: EventTarget;
  follow?: boolean;
  camera?: Camera | null;
  /** A following map takes no input of its own. */
  interactive?: boolean;
  /** F-06 worldview: which border the claimed areas' edge and the lines of control draw as. */
  worldview?: "official" | "control";
}

export interface Camera {
  center: [number, number];
  zoom: number;
}

type GeoJSONSetter = { setData?: (data: unknown) => void } | undefined;

function setSourceData(map: MapLibreMap, source: string, data: unknown) {
  (map.getSource(source) as GeoJSONSetter)?.setData?.(data);
}

/** What is on screen now, what was before the last change, and the fade in progress (if any). */
interface FadeState {
  paints: Map<number, UnitPaint> | null;
  before: Map<number, UnitPaint> | null;
  pending: number | null;
}

type PaintProperty = Parameters<MapLibreMap["setPaintProperty"]>[1];

const same = (a: UnitPaint | undefined, b: UnitPaint) =>
  a !== undefined && a.colour === b.colour && a.pattern === b.pattern;

/**
 * Only districts whose colour or pattern changed are written: each write makes MapLibre
 * re-colour that district's vertices in every layer that reads feature state.
 */
function changed(fade: FadeState): [number, UnitPaint][] {
  return [...(fade.paints ?? [])].filter(([id, paint]) => !same(fade.before?.get(id), paint));
}

function settle(map: MapLibreMap, fade: FadeState) {
  for (const [id, paint] of changed(fade)) {
    map.setFeatureState({ source: "units", id }, { c0: paint.colour });
  }
  fade.before = fade.paints;
  fade.pending = null;
}

function applyPaints(
  map: MapLibreMap,
  fade: FadeState,
  paints: Map<number, UnitPaint>,
  instant: boolean,
) {
  if (fade.pending !== null) {
    // A fade is still running: settle it before starting the next one.
    window.clearTimeout(fade.pending);
    settle(map, fade);
  }
  map.setPaintProperty("units-b", "fill-opacity-transition", { duration: 0, delay: 0 });
  map.setPaintProperty("units-b", "fill-opacity", 0);
  fade.before = fade.paints;
  fade.paints = paints;
  const updates = changed(fade);
  if (instant) {
    for (const [id, paint] of updates) {
      map.setFeatureState(
        { source: "units", id },
        { c0: paint.colour, c1: paint.colour, pat: paint.pattern },
      );
    }
    fade.before = paints;
    return;
  }
  for (const [id, paint] of updates) {
    map.setFeatureState({ source: "units", id }, { c1: paint.colour, pat: paint.pattern });
  }
  window.requestAnimationFrame(() => {
    map.setPaintProperty("units-b", "fill-opacity-transition", {
      duration: YEAR_FADE_MS,
      delay: 0,
    });
    map.setPaintProperty("units-b", "fill-opacity", 1);
  });
  fade.pending = window.setTimeout(() => settle(map, fade), YEAR_FADE_MS + 50);
}

function applySymbols(map: MapLibreMap, symbols: Props["symbols"]) {
  setSourceData(map, "symbols", symbols ?? { type: "FeatureCollection", features: [] });
  map.setLayoutProperty("symbols", "visibility", symbols ? "visible" : "none");
}

/**
 * Overview below zoom 5, detail from 5.5 (in between, whatever is shown stays): re-colouring a
 * year touches every vertex shown, and at national zooms the overview has a quarter of them.
 */
const DETAIL_ZOOM = 5.5;
const OVERVIEW_ZOOM = 5;

function pickGeometry(
  map: MapLibreMap,
  p: { geometry: MapGeometry | null; detail?: MapGeometry | null },
  shownNow: MapGeometry | null,
): MapGeometry | null {
  const zoom = map.getZoom();
  if (!p.detail) return p.geometry;
  if (zoom >= DETAIL_ZOOM) return p.detail;
  if (zoom < OVERVIEW_ZOOM) return p.geometry;
  return shownNow ?? p.geometry;
}

function applyWorldview(map: MapLibreMap, worldview: "official" | "control") {
  const show = (layer: string, on: boolean) =>
    map.setLayoutProperty(layer, "visibility", on ? "visible" : "none");
  show("claimed-border-official", worldview === "official");
  show("claimed-border-control", worldview === "control");
  show("control-lines", worldview === "control");
}

function applyGeometry(map: MapLibreMap, geometry: MapGeometry) {
  for (const [source, key] of GEOMETRY_SOURCES) setSourceData(map, source, geometry[key]);
  setSourceData(map, "labels", geometry.labels);
}

function paintClaims(map: MapLibreMap, claims: string[], theme: Theme) {
  const noFigure = palette[theme].map.noFigure;
  claims.forEach((_, i) => {
    map.setFeatureState(
      { source: "units", id: CLAIM_BASE + i },
      { c0: noFigure, c1: noFigure, pat: "hatch" },
    );
  });
}

export default function MapView(props: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  /** The style has loaded: layers and sources exist. */
  const ready = useRef(false);
  /** Shapes, and colours, have been handed to the map at least once. */
  const shaped = useRef(false);
  const painted = useRef(false);
  /** The shapes the map's sources hold now, so the same shapes are never sent twice. */
  const shown = useRef<MapGeometry | null>(null);
  const armed = useRef(false);
  const latest = useRef(props);
  const fade = useRef<FadeState>({ paints: null, before: null, pending: null });
  const hovered = useRef<number | null>(null);
  const selectedRef = useRef<number | null>(null);
  const [drawn, setDrawn] = useState(false);

  useEffect(() => {
    latest.current = props;
  });

  /** Once shapes and colours are both in, report the first idle frame as the map being ready. */
  const armReady = useCallback((map: MapLibreMap) => {
    if (armed.current || !shaped.current || !painted.current) return;
    armed.current = true;
    map.once("idle", () => {
      performance.mark("popmap:map-ready");
      setDrawn(true);
      latest.current.onReady();
    });
  }, []);

  /** Hand new shapes to the map; the first time, also fit India and colour everything. */
  const takeGeometry = useCallback(
    (map: MapLibreMap, geometry: MapGeometry) => {
      if (geometry !== shown.current) {
        applyGeometry(map, geometry);
        shown.current = geometry;
      }
      if (shaped.current) return;
      shaped.current = true;
      const current = latest.current;
      if (current.selected === null && !current.camera) {
        map.fitBounds(geometry.bounds, { padding: current.padding, animate: false });
      }
      paintClaims(map, current.claims, current.theme);
      if (current.paints) {
        applyPaints(map, fade.current, current.paints, true);
        painted.current = true;
      }
      armReady(map);
    },
    [armReady],
  );

  // Create the map once.
  useEffect(() => {
    if (!container.current) return;
    ensureGlobals();
    const p = latest.current;
    // Shapes already in hand go into the style itself, so MapLibre tiles them only once.
    shown.current = p.geometry;
    const map = new MapLibreMap({
      container: container.current,
      style: buildStyle(p.theme, p.geometry),
      ...(p.camera
        ? { center: p.camera.center, zoom: p.camera.zoom }
        : { bounds: p.geometry?.bounds ?? INDIA_BOUNDS }),
      fitBoundsOptions: { padding: p.padding },
      minZoom: 2.5,
      maxZoom: p.maxZoom,
      // The wide basemap's extent: beyond it there is no land or sea to draw.
      maxBounds: [
        [20, -25],
        [150, 58],
      ],
      interactive: p.interactive ?? true,
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      attributionControl: {
        compact: true,
        customAttribution:
          "District boundaries: DataMeet India (CC BY 2.5 IN), approximate · Natural Earth",
      },
    });
    performance.mark("popmap:map-created");
    map.touchZoomRotate.disableRotation();
    map.keyboard.disableRotation();
    map.getCanvas().setAttribute("aria-label", p.label);
    mapRef.current = map;

    // Patterns are drawn on demand, the first time a layer asks for them.
    map.setMissingStyleImageResolver((id) => {
      const name = MAP_IMAGES.find((n) => n === id);
      if (!name || map.hasImage(name)) return;
      const ratio = window.devicePixelRatio || 1;
      map.addImage(name, drawMapImage(name, latest.current.theme, ratio), { pixelRatio: ratio });
    });

    // The map credit shows in full on load. On narrow screens it sits over the map's top
    // corner, so it folds to its (i) button after five seconds, as the OpenStreetMap
    // attribution guidelines allow (section 1.5.2); MapLibre also folds it on the first drag.
    const fold = window.matchMedia("(max-width: 1023px)").matches
      ? window.setTimeout(() => {
          map
            .getContainer()
            .querySelector(".maplibregl-ctrl-attrib")
            ?.classList.remove("maplibregl-compact-show");
        }, 5000)
      : undefined;

    map.on("load", () => {
      performance.mark("popmap:map-loaded");
      const current = latest.current;
      // The container has its final size now.
      map.resize();
      ready.current = true;
      const first = pickGeometry(map, current, null);
      if (first) takeGeometry(map, first);
      applySymbols(map, current.symbols);
      applyWorldview(map, current.worldview ?? "official");
      if (current.selected !== null) {
        map.setFeatureState({ source: "units", id: current.selected }, { selected: true });
        selectedRef.current = current.selected;
      }
    });

    const unitAt = (e: MapMouseEvent): number | null => {
      const found = map.queryRenderedFeatures(e.point, { layers: ["units-a"] })[0];
      return found && typeof found.id === "number" ? found.id : null;
    };
    map.on("zoomend", () => {
      if (!ready.current) return;
      const want = pickGeometry(map, latest.current, shown.current);
      if (want && want !== shown.current) {
        applyGeometry(map, want);
        shown.current = want;
      }
    });
    map.on("move", () => {
      const c = map.getCenter();
      if (latest.current.follow) return;
      latest.current.cameraBus?.dispatchEvent(
        new CustomEvent<Camera>("camera", {
          detail: { center: [c.lng, c.lat], zoom: map.getZoom() },
        }),
      );
    });
    map.on("mousemove", (e) => {
      const id = unitAt(e);
      if (id !== hovered.current) {
        if (hovered.current !== null) {
          map.setFeatureState({ source: "units", id: hovered.current }, { hover: false });
        }
        if (id !== null) map.setFeatureState({ source: "units", id }, { hover: true });
        hovered.current = id;
      }
      map.getCanvas().style.cursor = id !== null && id < CLAIM_BASE ? "pointer" : "";
      latest.current.onHover({ id, x: e.point.x, y: e.point.y });
    });
    map.on("mouseout", () => {
      if (hovered.current !== null) {
        map.setFeatureState({ source: "units", id: hovered.current }, { hover: false });
        hovered.current = null;
      }
      latest.current.onHover({ id: null, x: 0, y: 0 });
    });
    map.on("click", (e) => {
      const id = unitAt(e);
      latest.current.onSelect(id !== null && id < CLAIM_BASE ? id : null);
    });

    return () => {
      ready.current = false;
      shaped.current = false;
      painted.current = false;
      armed.current = false;
      shown.current = null;
      window.clearTimeout(fold);
      map.remove();
      mapRef.current = null;
    };
  }, [takeGeometry]);

  // The overview, then the detail: same features, finer shapes. Colours stay as they are.
  useEffect(() => {
    const map = mapRef.current;
    const pick =
      map && pickGeometry(map, { geometry: props.geometry, detail: props.detail }, shown.current);
    if (map && ready.current && pick) takeGeometry(map, pick);
  }, [props.geometry, props.detail, takeGeometry]);

  // Year, layer or theme changed: new colours. The first colours appear at once.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready.current || !shaped.current || !props.paints) return;
    applyPaints(map, fade.current, props.paints, props.reducedMotion || !painted.current);
    painted.current = true;
    armReady(map);
  }, [props.paints, props.reducedMotion, armReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (map && ready.current) applySymbols(map, props.symbols);
  }, [props.symbols]);

  // Theme changed: line, label and basemap colours, and the pattern images.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready.current) return;
    for (const [layer, paint] of Object.entries(themePaint(props.theme))) {
      for (const [property, value] of Object.entries(paint)) {
        map.setPaintProperty(layer, property as PaintProperty, value as never);
      }
    }
    const ratio = window.devicePixelRatio || 1;
    for (const name of MAP_IMAGES) {
      // A pattern no layer has asked for yet is drawn in the right theme when it is.
      if (map.hasImage(name)) map.updateImage(name, drawMapImage(name, props.theme, ratio));
    }
    paintClaims(map, props.claims, props.theme);
  }, [props.theme, props.claims]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready.current) return;
    if (selectedRef.current !== null) {
      map.setFeatureState({ source: "units", id: selectedRef.current }, { selected: false });
    }
    if (props.selected !== null) {
      map.setFeatureState({ source: "units", id: props.selected }, { selected: true });
    }
    selectedRef.current = props.selected;
  }, [props.selected]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !props.focus) return;
    // Before the map has drawn (a place opened from a link) there is nothing to animate from.
    map.fitBounds(props.focus.bounds, {
      padding: latest.current.padding,
      maxZoom: 8,
      duration: latest.current.reducedMotion || !armed.current ? 0 : 800,
    });
  }, [props.focus]);

  useEffect(() => {
    const map = mapRef.current;
    if (map && ready.current) applyWorldview(map, props.worldview ?? "official");
  }, [props.worldview]);

  // A following map (swipe) copies the leading map's camera.
  useEffect(() => {
    const map = mapRef.current;
    const bus = props.cameraBus;
    if (!map || !bus || !props.follow) return;
    const on = (e: Event) => {
      const { center, zoom } = (e as CustomEvent<Camera>).detail;
      map.jumpTo({ center, zoom });
    };
    bus.addEventListener("camera", on);
    return () => bus.removeEventListener("camera", on);
  }, [props.cameraBus, props.follow]);

  // MapLibre styles its container as position: relative, so an outer box does the placing.
  return (
    <div className="absolute inset-0" aria-busy={!drawn} data-map={drawn ? "ready" : "loading"}>
      <div ref={container} className="h-full w-full" />
    </div>
  );
}
