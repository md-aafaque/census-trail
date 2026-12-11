"use client";

/**
 * Compare (F-03): the bar that sets how two censuses are compared, and the swipe divider. The later
 * census is the one on the timeline; the earlier one is chosen here.
 */
import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { ROUNDS } from "../state";
import { Icon } from "./icons";

interface BarProps {
  mode: "change" | "swipe";
  onMode: (mode: "change" | "swipe") => void;
  from: number;
  onFrom: (from: number) => void;
  to: number;
  /** Null when the layer has a change map; otherwise why it has none. */
  changeUnavailable: string | null;
  onClose: () => void;
  compact: boolean;
}

export function CompareBar(props: BarProps) {
  const earlier = ROUNDS.filter((r) => r < props.to);
  return (
    <section
      aria-label="Compare two censuses"
      className={`pointer-events-auto flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border border-line bg-surface px-3 py-2 text-sm shadow-[var(--shadow-float)] ${props.compact ? "" : "max-w-[640px]"}`}
    >
      <div
        role="radiogroup"
        aria-label="Compare as"
        className="flex rounded-lg border border-line bg-sunken p-0.5"
      >
        {(["change", "swipe"] as const).map((m) => (
          <button
            key={m}
            type="button"
            role="radio"
            aria-checked={props.mode === m}
            disabled={m === "change" && props.changeUnavailable !== null}
            onClick={() => props.onMode(m)}
            className={`h-8 rounded-md px-2.5 text-xs disabled:opacity-40 ${props.mode === m ? "bg-surface text-ink shadow-[0_0_0_1px_var(--line-strong)]" : "text-ink-2"}`}
          >
            {m === "change" ? "Change map" : "Side by side"}
          </button>
        ))}
      </div>
      <label className="flex items-center gap-1.5 text-ink-2">
        From
        <select
          value={props.from}
          onChange={(e) => props.onFrom(Number(e.target.value))}
          className="h-8 rounded-md border border-line-strong bg-surface px-1.5 text-ink"
        >
          {earlier.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
      </label>
      <span className="text-ink-2">
        to <strong className="font-semibold text-ink">{props.to}</strong>
        {!props.compact && <span className="text-ink-3"> (set on the timeline)</span>}
      </span>
      <button
        type="button"
        onClick={props.onClose}
        aria-label="Stop comparing"
        className="ml-auto grid h-8 w-8 place-items-center rounded-md text-ink-2 hover:bg-sunken"
      >
        <Icon name="close" size={16} />
      </button>
      {props.changeUnavailable && props.mode === "swipe" && (
        <p className="w-full text-xs text-ink-3">{props.changeUnavailable}</p>
      )}
    </section>
  );
}

interface DividerProps {
  /** Position of the divider, as a share of the map's width (0–1). */
  at: number;
  onMove: (at: number) => void;
  left: string;
  right: string;
}

/** The swipe divider: drag it, or focus it and use the arrow keys. */
export function SwipeDivider({ at, onMove, left, right }: DividerProps) {
  const box = useRef<HTMLDivElement>(null);
  const move = (e: PointerEvent) => {
    const rect = box.current?.getBoundingClientRect();
    if (rect) onMove(Math.max(0.05, Math.min(0.95, (e.clientX - rect.left) / rect.width)));
  };
  const onKey = (e: KeyboardEvent) => {
    const step = e.shiftKey ? 0.1 : 0.02;
    if (e.key === "ArrowLeft") onMove(Math.max(0.05, at - step));
    else if (e.key === "ArrowRight") onMove(Math.min(0.95, at + step));
    else return;
    e.preventDefault();
  };
  return (
    <div ref={box} className="pointer-events-none absolute inset-0 z-[5]">
      <div
        className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-surface shadow-[0_0_0_1px_var(--line-strong)]"
        style={{ left: `${at * 100}%` }}
      />
      <div
        className="absolute top-3 -translate-x-full pr-3 text-sm font-semibold"
        style={{ left: `${at * 100}%` }}
      >
        <span className="rounded-md bg-surface/90 px-2 py-1 shadow-[var(--shadow-float)]">
          {left}
        </span>
      </div>
      <div className="absolute top-3 pl-3 text-sm font-semibold" style={{ left: `${at * 100}%` }}>
        <span className="rounded-md bg-surface/90 px-2 py-1 shadow-[var(--shadow-float)]">
          {right}
        </span>
      </div>
      <div
        role="slider"
        tabIndex={0}
        aria-label={`Divider between ${left} (left) and ${right} (right)`}
        aria-valuemin={5}
        aria-valuemax={95}
        aria-valuenow={Math.round(at * 100)}
        aria-valuetext={`${Math.round(at * 100)}% of the map shows ${left}`}
        onKeyDown={onKey}
        onPointerDown={(e) => {
          (e.target as Element).setPointerCapture?.(e.pointerId);
          move(e);
        }}
        onPointerMove={(e) => {
          if (e.buttons === 1) move(e);
        }}
        className="pointer-events-auto absolute top-1/2 grid h-11 w-11 -translate-x-1/2 -translate-y-1/2 cursor-ew-resize touch-none place-items-center rounded-full border border-line-strong bg-surface text-ink-2 shadow-[var(--shadow-float)]"
        style={{ left: `${at * 100}%` }}
      >
        <Icon name="prev" size={14} />
      </div>
    </div>
  );
}
