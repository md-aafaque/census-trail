"use client";

/**
 * Census timeline (F-02). By default it snaps to the 12 census rounds. With "Years between
 * censuses" on, it moves year by year and the years between censuses are interpolated (between.ts);
 * the spans no curve may cross are shaded. Keyboard: ←/→ step, Home/End jump, PageUp/PageDown
 * move three censuses (or 10 years), Space plays or pauses. Touch targets are 44 px.
 */
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { DISCONTINUITIES } from "../between";
import { formatNumber } from "../format";
import { FIRST_YEAR, LAST_YEAR, ROUNDS } from "../state";
import { Icon } from "./icons";

/** Time per census when playing census to census, and per year when playing every year. */
const STEP_MS = { census: 1400, year: 250 };
const SPEEDS = [0.5, 1, 2];
const SPAN = LAST_YEAR - FIRST_YEAR;

interface Props {
  round: number;
  onRound: (round: number) => void;
  between: boolean;
  onBetween: (between: boolean) => void;
  /** India's population by round (and at the year shown), for the sparkline and the readout. */
  india: Map<number, { value: number | null; flags: string[] }>;
  /** Open India in the place panel, where its notes explain a caveat on the total. */
  onIndia: () => void;
  compact?: boolean;
  /** 768–1023 px: a full timeline, but every third census labelled. */
  narrow?: boolean;
}

const pos = (year: number) => ((year - FIRST_YEAR) / SPAN) * 100;

export function Timeline({
  round,
  onRound,
  between,
  onBetween,
  india,
  onIndia,
  compact,
  narrow,
}: Props) {
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const track = useRef<HTMLDivElement>(null);
  const isCensus = ROUNDS.includes(round);

  /** One step forward or back: a census, or a year. */
  const stepFrom = (year: number, delta: number) => {
    if (between) return Math.max(FIRST_YEAR, Math.min(LAST_YEAR, year + delta));
    const i = ROUNDS.findIndex((r) => r >= year);
    const from = i < 0 ? ROUNDS.length - 1 : i;
    return ROUNDS[Math.max(0, Math.min(ROUNDS.length - 1, from + delta))];
  };

  useEffect(() => {
    if (!playing) return;
    const timer = window.setTimeout(
      () => {
        if (round >= LAST_YEAR) setPlaying(false);
        else onRound(stepFrom(round, 1));
      },
      (between ? STEP_MS.year : STEP_MS.census) / speed,
    );
    return () => window.clearTimeout(timer);
    // stepFrom depends only on `between`, which is listed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, round, onRound, between, speed]);

  const togglePlay = () => {
    if (!playing && round >= LAST_YEAR) onRound(FIRST_YEAR);
    setPlaying((p) => !p);
  };

  const onKey = (e: KeyboardEvent) => {
    const big = between ? 10 : 3;
    const moves: Record<string, number> = {
      ArrowLeft: stepFrom(round, -1),
      ArrowDown: stepFrom(round, -1),
      ArrowRight: stepFrom(round, 1),
      ArrowUp: stepFrom(round, 1),
      Home: FIRST_YEAR,
      End: LAST_YEAR,
      PageDown: stepFrom(round, -big),
      PageUp: stepFrom(round, big),
    };
    if (e.key in moves) {
      e.preventDefault();
      setPlaying(false);
      onRound(moves[e.key]);
    } else if (e.key === " ") {
      e.preventDefault();
      togglePlay();
    }
  };

  const pick = (e: PointerEvent) => {
    const rect = track.current?.getBoundingClientRect();
    if (!rect) return;
    const t = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const year = FIRST_YEAR + t * SPAN;
    onRound(between ? Math.round(year) : ROUNDS[Math.round(t * (ROUNDS.length - 1))]);
  };

  // Before India's totals have loaded, the sparkline and total are left blank, never "No total".
  const loaded = india.size > 0;
  const total = india.get(round);
  const max = Math.max(...ROUNDS.map((r) => india.get(r)?.value ?? 0));
  const caveat = total?.flags.includes("partial-coverage")
    ? "Partial coverage"
    : total?.flags.includes("includes-source-estimates")
      ? "Includes estimates"
      : null;
  const blocked = between
    ? DISCONTINUITIES.map((d) => {
        const from = [...ROUNDS].reverse().find((r) => r < d.year) ?? FIRST_YEAR;
        return { ...d, from, to: from + 10 };
      })
    : [];
  const yearLabel = isCensus ? "Census" : "Between censuses";
  const toggle = (
    <button
      type="button"
      role="switch"
      aria-checked={between}
      onClick={() => {
        setPlaying(false);
        onBetween(!between);
      }}
      className={`flex shrink-0 items-center gap-2 rounded-lg px-2 text-xs ${compact ? "h-11" : "h-7"} ${between ? "text-ink" : "text-ink-2"} hover:bg-sunken`}
    >
      <span
        aria-hidden="true"
        className={`relative h-4 w-7 rounded-full transition-colors ${between ? "bg-ink" : "bg-line-strong"}`}
      >
        <span
          className={`absolute top-0.5 h-3 w-3 rounded-full bg-surface transition-[left] ${between ? "left-[14px]" : "left-0.5"}`}
        />
      </span>
      {compact ? "Every year" : "Years between censuses"}
    </button>
  );

  return (
    <footer className="z-10 flex h-[76px] shrink-0 items-center gap-2 border-t border-line bg-surface px-3 lg:h-[88px] lg:gap-4 lg:px-5">
      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={togglePlay}
          aria-label={
            playing ? "Pause" : between ? "Play year by year" : "Play through the censuses"
          }
          className="grid h-11 w-11 place-items-center rounded-full bg-ink text-surface"
        >
          <Icon name={playing ? "pause" : "play"} />
        </button>
        {!compact && (
          <>
            <button
              type="button"
              onClick={() => onRound(stepFrom(round, -1))}
              disabled={round <= FIRST_YEAR}
              aria-label={between ? "Previous year" : "Previous census"}
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 disabled:opacity-40"
            >
              <Icon name="prev" />
            </button>
            <button
              type="button"
              onClick={() => onRound(stepFrom(round, 1))}
              disabled={round >= LAST_YEAR}
              aria-label={between ? "Next year" : "Next census"}
              className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 disabled:opacity-40"
            >
              <Icon name="next" />
            </button>
            <button
              type="button"
              onClick={() => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length])}
              aria-label={`Playback speed ${speed}×; change`}
              className="h-11 w-11 rounded-lg text-xs font-medium text-ink-2 hover:bg-sunken"
            >
              {speed}×
            </button>
          </>
        )}
      </div>
      <div className="w-12 lg:w-36">
        {!compact && <div className="text-xs text-ink-3">{yearLabel}</div>}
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
                (r) => `${pos(r) * 10},${30 - ((india.get(r)?.value ?? 0) / max) * 26}`,
              ).join(" ")}
            />
          </svg>
        )}
        <div
          ref={track}
          role="slider"
          tabIndex={0}
          aria-label={between ? "Year" : "Census year"}
          aria-valuemin={FIRST_YEAR}
          aria-valuemax={LAST_YEAR}
          aria-valuenow={round}
          aria-valuetext={isCensus ? `Census ${round}` : `${round}, between censuses`}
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
          {blocked.map((b) => (
            <div
              key={b.year}
              title={`No values between ${b.from} and ${b.to}: ${b.event}`}
              className="legend-hatch absolute top-[9px] h-2.5 rounded-sm opacity-80"
              style={{ left: `${pos(b.from)}%`, width: `${pos(b.to) - pos(b.from)}%` }}
            />
          ))}
          <div
            className="absolute left-0 top-[13px] h-0.5 rounded bg-ink"
            style={{ width: `${pos(round)}%` }}
          />
          {ROUNDS.map((r, i) => {
            // On a phone the track is narrow: only its ends are labelled.
            const labelled = compact
              ? i === 0 || i === ROUNDS.length - 1
              : !narrow || i % 3 === 0 || i === ROUNDS.length - 1;
            return (
              <div
                key={r}
                className="absolute top-[9px] -translate-x-1/2"
                style={{ left: `${pos(r)}%` }}
              >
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
            className={`absolute top-[5px] h-[18px] w-[18px] -translate-x-1/2 rounded-full border-[3px] shadow ${isCensus ? "border-surface bg-ink" : "border-dashed border-ink bg-surface"}`}
            style={{ left: `${pos(round)}%` }}
          />
        </div>
      </div>
      {compact && toggle}
      {!compact && (
        <div className="w-72 shrink-0">
          {toggle}
          <div className="pl-2 leading-tight">
            <div className="text-xs text-ink-3">
              India, {round}
              {isCensus ? "" : ", interpolated"}
              {caveat && ` · ${caveat}`}
              {caveat && (
                <button
                  type="button"
                  onClick={onIndia}
                  aria-label={`${caveat}: open India's notes`}
                  className="ml-0.5 inline-grid h-5 w-5 place-items-center rounded align-middle text-ink-2 hover:bg-sunken"
                >
                  <Icon name="info" size={13} />
                </button>
              )}
            </div>
            <div className="text-sm font-semibold">
              {!loaded
                ? "\u00a0"
                : total?.value != null
                  ? `${formatNumber(total.value, 0)} people`
                  : isCensus
                    ? "No total"
                    : "No interpolated total"}
            </div>
          </div>
        </div>
      )}
    </footer>
  );
}
