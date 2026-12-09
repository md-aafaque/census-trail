"use client";

/**
 * Census timeline (F-02): snaps to the 12 census rounds. Keyboard: ←/→ step, Home/End jump,
 * PageUp/PageDown move three censuses, Space plays or pauses. Touch targets are 44 px.
 */
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { formatNumber } from "../format";
import { ROUNDS } from "../state";
import { Icon } from "./icons";

const STEP_MS = 1400;

interface Props {
  round: number;
  onRound: (round: number) => void;
  /** India's population by round, for the sparkline and the readout. */
  india: Map<number, { value: number | null; flags: string[] }>;
  /** Open India in the place panel, where its notes explain a caveat on the total. */
  onIndia: () => void;
  compact?: boolean;
}

export function Timeline({ round, onRound, india, onIndia, compact }: Props) {
  const [playing, setPlaying] = useState(false);
  const track = useRef<HTMLDivElement>(null);
  const index = ROUNDS.indexOf(round);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setTimeout(() => {
      if (index >= ROUNDS.length - 1) setPlaying(false);
      else onRound(ROUNDS[index + 1]);
    }, STEP_MS);
    return () => window.clearTimeout(timer);
  }, [playing, index, onRound]);

  const go = (i: number) => onRound(ROUNDS[Math.max(0, Math.min(ROUNDS.length - 1, i))]);

  const togglePlay = () => {
    if (!playing && index === ROUNDS.length - 1) onRound(ROUNDS[0]);
    setPlaying((p) => !p);
  };

  const onKey = (e: KeyboardEvent) => {
    const moves: Record<string, number> = {
      ArrowLeft: index - 1,
      ArrowDown: index - 1,
      ArrowRight: index + 1,
      ArrowUp: index + 1,
      Home: 0,
      End: ROUNDS.length - 1,
      PageDown: index - 3,
      PageUp: index + 3,
    };
    if (e.key in moves) {
      e.preventDefault();
      setPlaying(false);
      go(moves[e.key]);
    } else if (e.key === " ") {
      e.preventDefault();
      togglePlay();
    }
  };

  const pick = (e: PointerEvent) => {
    const rect = track.current?.getBoundingClientRect();
    if (!rect) return;
    const t = (e.clientX - rect.left) / rect.width;
    go(Math.round(t * (ROUNDS.length - 1)));
  };

  // Before India's totals have loaded, the sparkline and total are left blank, never "No total".
  const loaded = india.size > 0;
  const total = india.get(round);
  const max = Math.max(...[...india.values()].map((v) => v.value ?? 0));
  const caveat = total?.flags.includes("partial-coverage")
    ? "Partial coverage"
    : total?.flags.includes("includes-source-estimates")
      ? "Includes estimates"
      : null;

  return (
    <footer className="z-10 flex h-[76px] shrink-0 items-center gap-2 border-t border-line bg-surface px-3 lg:h-[88px] lg:gap-4 lg:px-5">
      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={togglePlay}
          aria-label={playing ? "Pause" : "Play through the censuses"}
          className="grid h-11 w-11 place-items-center rounded-full bg-ink text-surface"
        >
          <Icon name={playing ? "pause" : "play"} />
        </button>
        {!compact && (
          <>
            <button
              type="button"
              onClick={() => go(index - 1)}
              disabled={index === 0}
              aria-label="Previous census"
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 disabled:opacity-40"
            >
              <Icon name="prev" />
            </button>
            <button
              type="button"
              onClick={() => go(index + 1)}
              disabled={index === ROUNDS.length - 1}
              aria-label="Next census"
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 disabled:opacity-40"
            >
              <Icon name="next" />
            </button>
          </>
        )}
      </div>
      <div className="w-12 lg:w-36">
        {!compact && <div className="text-xs text-ink-3">Census</div>}
        <div
          className="text-xl font-semibold leading-7 tracking-tight [font-variant-numeric:proportional-nums] lg:text-3xl lg:leading-9"
          aria-live="polite"
        >
          {round}
        </div>
      </div>
      <div className="min-w-0 flex-1 px-2">
        {!compact && loaded && (
          <svg
            className="block h-[30px] w-full overflow-visible"
            viewBox="0 0 1000 30"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <polyline
              fill="none"
              className="stroke-ink-3"
              strokeWidth={1.5}
              vectorEffect="non-scaling-stroke"
              points={ROUNDS.map(
                (r, i) =>
                  `${(i / (ROUNDS.length - 1)) * 1000},${30 - ((india.get(r)?.value ?? 0) / max) * 26}`,
              ).join(" ")}
            />
          </svg>
        )}
        <div
          ref={track}
          role="slider"
          tabIndex={0}
          aria-label="Census year"
          aria-valuemin={ROUNDS[0]}
          aria-valuemax={ROUNDS[ROUNDS.length - 1]}
          aria-valuenow={round}
          aria-valuetext={`Census ${round}`}
          onKeyDown={onKey}
          onPointerDown={(e) => {
            (e.target as Element).setPointerCapture?.(e.pointerId);
            setPlaying(false);
            pick(e);
          }}
          onPointerMove={(e) => {
            if (e.buttons === 1) pick(e);
          }}
          className="relative h-11 cursor-pointer touch-none rounded-md"
        >
          <div className="absolute inset-x-0 top-[13px] h-0.5 rounded bg-line-strong" />
          <div
            className="absolute left-0 top-[13px] h-0.5 rounded bg-ink"
            style={{ width: `${(index / (ROUNDS.length - 1)) * 100}%` }}
          />
          {ROUNDS.map((r, i) => {
            const left = `${(i / (ROUNDS.length - 1)) * 100}%`;
            const labelled = !compact || i % 3 === 0 || i === ROUNDS.length - 1;
            return (
              <div key={r} className="absolute top-[9px] -translate-x-1/2" style={{ left }}>
                <div className="mx-auto h-2.5 w-px bg-line-strong" />
                {labelled && (
                  <div
                    className={`mt-1.5 text-xs ${r === round ? "font-semibold text-ink" : "text-ink-3"}`}
                  >
                    {r}
                  </div>
                )}
              </div>
            );
          })}
          <div
            className="absolute top-[5px] h-[18px] w-[18px] -translate-x-1/2 rounded-full border-[3px] border-surface bg-ink shadow"
            style={{ left: `${(index / (ROUNDS.length - 1)) * 100}%` }}
          />
        </div>
      </div>
      {!compact && (
        <div className="w-56 shrink-0">
          <div className="text-xs text-ink-3">India, {round}</div>
          <div className="text-sm font-semibold">
            {!loaded
              ? "\u00a0"
              : total?.value != null
                ? `${formatNumber(total.value, 0)} people`
                : "No total"}
          </div>
          {caveat && (
            <div className="flex items-center gap-1 text-xs text-ink-3">
              {caveat}
              <button
                type="button"
                onClick={onIndia}
                aria-label={`${caveat}: open India's notes`}
                className="grid h-6 w-6 place-items-center rounded text-ink-2 hover:bg-sunken"
              >
                <Icon name="info" size={14} />
              </button>
            </div>
          )}
        </div>
      )}
    </footer>
  );
}
