/**
 * The explorer's shareable state lives in the URL (F-11): layer, census round, growth measure,
 * selected place and view. Defaults are left out so links stay short.
 */
import { useCallback, useSyncExternalStore } from "react";
import { DEFAULT_LAYER, LAYERS, type GrowthMeasure, type LayerId } from "./copy";

export const ROUNDS = [1901, 1911, 1921, 1931, 1941, 1951, 1961, 1971, 1981, 1991, 2001, 2011];

export interface ViewState {
  layer: LayerId;
  round: number;
  growth: GrowthMeasure;
  place: string | null;
  view: "map" | "table";
  /** "Years between censuses" (F-02): any year 1901–2011, interpolated between censuses. */
  between: boolean;
  /** Places pinned to compare their charts (F-04), at most MAX_PINS. */
  pins: string[];
  /** Compare (F-03): two censuses as a change map or side by side; null when off. */
  compare: "change" | "swipe" | null;
  /** The earlier census when comparing (the later one is `round`). */
  from: number;
  /** Worldview (F-06, ADR-0004): India's official view, or the lines of control as drawn on the ground. */
  borders: "official" | "control";
}

/** The earlier census a comparison starts from by default: 1951, or the first census. */
export function defaultFrom(round: number): number {
  return round > 1951 ? 1951 : ROUNDS[0];
}

export const MAX_PINS = 4;

export const FIRST_YEAR = ROUNDS[0];
export const LAST_YEAR = ROUNDS[ROUNDS.length - 1];

/** The census round nearest to a year (the later one on a tie). */
export function nearestRound(year: number): number {
  return ROUNDS.reduce((best, r) => (Math.abs(r - year) <= Math.abs(best - year) ? r : best));
}

export const DEFAULT_STATE: ViewState = {
  layer: DEFAULT_LAYER,
  round: 2011,
  growth: "interval",
  place: null,
  view: "map",
  between: false,
  pins: [],
  compare: null,
  from: 1951,
  borders: "official",
};

const PLACE = /^in\.c2011\.(country|state|district)\.\d{2,3}$/;

export function parseState(search: string): ViewState {
  const q = new URLSearchParams(search);
  const layer = q.get("layer");
  const year = Number(q.get("year"));
  const place = q.get("place");
  const between = q.get("between") === "1";
  const inRange = Number.isInteger(year) && year >= FIRST_YEAR && year <= LAST_YEAR;
  const compareParam = q.get("compare");
  const compare = compareParam === "change" || compareParam === "swipe" ? compareParam : null;
  const round = !inRange ? DEFAULT_STATE.round : between && !compare ? year : nearestRound(year);
  const fromParam = Number(q.get("from"));
  return {
    layer: LAYERS.includes(layer as LayerId) ? (layer as LayerId) : DEFAULT_STATE.layer,
    round,
    growth: q.get("growth") === "annual" ? "annual" : "interval",
    place: place && PLACE.test(place) ? place : null,
    view: q.get("view") === "table" ? "table" : "map",
    between: between && !compare,
    compare,
    borders: q.get("borders") === "control" ? "control" : "official",
    from: ROUNDS.includes(fromParam) && fromParam < round ? fromParam : defaultFrom(round),
    pins: [...new Set((q.get("pins") ?? "").split(","))]
      .filter((id) => PLACE.test(id))
      .slice(0, MAX_PINS),
  };
}

export function serializeState(state: ViewState): string {
  const q = new URLSearchParams();
  if (state.layer !== DEFAULT_STATE.layer) q.set("layer", state.layer);
  if (state.round !== DEFAULT_STATE.round) q.set("year", String(state.round));
  if (state.growth !== DEFAULT_STATE.growth) q.set("growth", state.growth);
  if (state.place) q.set("place", state.place);
  if (state.view !== DEFAULT_STATE.view) q.set("view", state.view);
  if (state.between) q.set("between", "1");
  if (state.pins.length) q.set("pins", state.pins.join(","));
  if (state.borders !== DEFAULT_STATE.borders) q.set("borders", state.borders);
  if (state.compare) {
    q.set("compare", state.compare);
    q.set("from", String(state.from));
  }
  const text = q.toString();
  return text ? `?${text}` : "";
}

const EVENT = "popmap:state";

function subscribe(onChange: () => void): () => void {
  window.addEventListener("popstate", onChange);
  window.addEventListener(EVENT, onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(EVENT, onChange);
  };
}

function snapshot(): string {
  return window.location.search;
}

/** The current state, and a function that updates it (replacing the URL, not adding history). */
export function useViewState(): [ViewState, (patch: Partial<ViewState>) => void] {
  const search = useSyncExternalStore(subscribe, snapshot, () => "");
  const state = parseState(search);
  const update = useCallback((patch: Partial<ViewState>) => {
    const next = { ...parseState(window.location.search), ...patch };
    const url = `${window.location.pathname}${serializeState(next)}${window.location.hash}`;
    window.history.replaceState(window.history.state, "", url);
    window.dispatchEvent(new Event(EVENT));
  }, []);
  return [state, update];
}
