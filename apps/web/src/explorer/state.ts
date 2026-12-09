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
}

export const DEFAULT_STATE: ViewState = {
  layer: DEFAULT_LAYER,
  round: 2011,
  growth: "interval",
  place: null,
  view: "map",
};

const PLACE = /^in\.c2011\.(country|state|district)\.\d{2,3}$/;

export function parseState(search: string): ViewState {
  const q = new URLSearchParams(search);
  const layer = q.get("layer");
  const round = Number(q.get("year"));
  const place = q.get("place");
  return {
    layer: LAYERS.includes(layer as LayerId) ? (layer as LayerId) : DEFAULT_STATE.layer,
    round: ROUNDS.includes(round) ? round : DEFAULT_STATE.round,
    growth: q.get("growth") === "annual" ? "annual" : "interval",
    place: place && PLACE.test(place) ? place : null,
    view: q.get("view") === "table" ? "table" : "map",
  };
}

export function serializeState(state: ViewState): string {
  const q = new URLSearchParams();
  if (state.layer !== DEFAULT_STATE.layer) q.set("layer", state.layer);
  if (state.round !== DEFAULT_STATE.round) q.set("year", String(state.round));
  if (state.growth !== DEFAULT_STATE.growth) q.set("growth", state.growth);
  if (state.place) q.set("place", state.place);
  if (state.view !== DEFAULT_STATE.view) q.set("view", state.view);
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
