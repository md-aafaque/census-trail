"use client";

import { useRef, type KeyboardEvent } from "react";
import type { Theme } from "@/design/palette";
import { LAYER_TAB, LAYERS, type LayerId } from "../copy";
import type { Unit } from "../data";
import { Icon } from "./icons";
import { Search } from "./Search";

interface Props {
  layer: LayerId;
  onLayer: (layer: LayerId) => void;
  units: Unit[];
  onPick: (index: number) => void;
  view: "map" | "table";
  onView: (view: "map" | "table") => void;
  onSources: () => void;
  theme: Theme;
  onTheme: (theme: Theme) => void;
  mobile: boolean;
  /** Compare two censuses (F-03). */
  comparing: boolean;
  onCompare: () => void;
}

/** Layer choice is a radio group: arrow keys move between layers (roving focus). */
function LayerChoice({
  layer,
  onLayer,
  full,
}: {
  layer: LayerId;
  onLayer: (l: LayerId) => void;
  full: boolean;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: KeyboardEvent, i: number) => {
    const delta =
      e.key === "ArrowRight" || e.key === "ArrowDown"
        ? 1
        : e.key === "ArrowLeft" || e.key === "ArrowUp"
          ? -1
          : 0;
    if (!delta) return;
    e.preventDefault();
    const next = (i + delta + LAYERS.length) % LAYERS.length;
    onLayer(LAYERS[next]);
    refs.current[next]?.focus();
  };
  return (
    <div
      role="radiogroup"
      aria-label="Layer"
      className={full ? "grid grid-cols-4 px-2" : "ml-3 flex h-14 shrink-0 whitespace-nowrap"}
    >
      {LAYERS.map((l, i) => {
        const on = l === layer;
        return (
          <button
            key={l}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={on}
            tabIndex={on ? 0 : -1}
            onClick={() => onLayer(l)}
            onKeyDown={(e) => onKey(e, i)}
            className={`relative px-3 text-sm font-medium ${full ? "h-11 px-1" : "h-14"} ${
              on
                ? "text-ink after:absolute after:inset-x-2.5 after:-bottom-px after:h-0.5 after:rounded after:bg-ink"
                : "text-ink-2 hover:text-ink"
            }`}
          >
            {LAYER_TAB[l]}
          </button>
        );
      })}
    </div>
  );
}

export function TopBar(props: Props) {
  const themeButton = (
    <button
      type="button"
      onClick={() => props.onTheme(props.theme === "dark" ? "light" : "dark")}
      aria-label={props.theme === "dark" ? "Use the light theme" : "Use the dark theme"}
      className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 hover:bg-sunken lg:h-9 lg:w-9"
    >
      <Icon name="theme" />
    </button>
  );
  const viewToggle = (
    <div
      role="radiogroup"
      aria-label="View"
      className="flex rounded-lg border border-line bg-sunken p-0.5"
    >
      {(["map", "table"] as const).map((v) => (
        <button
          key={v}
          type="button"
          role="radio"
          aria-checked={props.view === v}
          onClick={() => props.onView(v)}
          className={`flex h-[30px] items-center gap-1.5 rounded-md px-2.5 text-sm ${props.view === v ? "bg-surface text-ink shadow-[0_0_0_1px_var(--line-strong)]" : "text-ink-2"}`}
        >
          <Icon name={v} size={18} />
          {v === "map" ? "Map" : "Table"}
        </button>
      ))}
    </div>
  );

  if (props.mobile) {
    return (
      <header className="z-30 shrink-0 border-b border-line bg-surface">
        <div className="flex h-12 items-center justify-between gap-2 pl-4 pr-1">
          <span className="font-serif text-[19px] font-semibold tracking-tight">pop-map</span>
          <div className="flex items-center">
            <button
              type="button"
              onClick={() => props.onView(props.view === "map" ? "table" : "map")}
              aria-label={props.view === "map" ? "Show the table" : "Show the map"}
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2"
            >
              <Icon name={props.view === "map" ? "table" : "map"} />
            </button>
            <button
              type="button"
              onClick={props.onCompare}
              aria-pressed={props.comparing}
              aria-label="Compare two censuses"
              className={`grid h-11 w-11 place-items-center rounded-lg ${props.comparing ? "bg-ink text-surface" : "text-ink-2"}`}
            >
              <Icon name="compare" />
            </button>
            <button
              type="button"
              onClick={props.onSources}
              aria-label="Sources"
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2"
            >
              <Icon name="book" />
            </button>
            {themeButton}
          </div>
        </div>
        <div className="px-4 pb-2">
          <Search units={props.units} onPick={props.onPick} compact />
        </div>
        <LayerChoice layer={props.layer} onLayer={props.onLayer} full />
      </header>
    );
  }

  // One row from 1024 px. Below 1360 px some words give way, so that the search box keeps its room.
  return (
    <header className="z-30 flex h-14 shrink-0 items-center gap-2 border-b border-line bg-surface pl-5 pr-3 min-[1360px]:gap-4">
      <div className="flex items-baseline gap-2.5 whitespace-nowrap">
        <span className="font-serif text-[21px] font-semibold tracking-tight">pop-map</span>
        <span className="hidden text-xs text-ink-3 min-[1360px]:inline">
          India · censuses 1901–2011
        </span>
      </div>
      <LayerChoice layer={props.layer} onLayer={props.onLayer} full={false} />
      <div className="flex-1" />
      <Search units={props.units} onPick={props.onPick} />
      {viewToggle}
      <button
        type="button"
        onClick={props.onCompare}
        aria-pressed={props.comparing}
        aria-label="Compare two censuses"
        title="Compare two censuses"
        className={`flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm ${props.comparing ? "bg-ink text-surface" : "text-ink-2 hover:bg-sunken"}`}
      >
        <Icon name="compare" size={18} />
        <span className="hidden min-[1360px]:inline">Compare</span>
      </button>
      <button
        type="button"
        onClick={props.onSources}
        aria-label="Sources"
        title="Sources"
        className="flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm text-ink-2 hover:bg-sunken"
      >
        <Icon name="book" size={18} />
        <span className="hidden min-[1360px]:inline">Sources</span>
      </button>
      {themeButton}
    </header>
  );
}
