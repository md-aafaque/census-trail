"use client";

import { classify, scales } from "@/design/scales";
import type { Theme } from "@/design/palette";
import { observation, type ValuesDoc } from "../data";
import { formatNumber } from "../format";
import { onScale } from "../paint";
import { ROUNDS } from "../state";

interface Props {
  doc: ValuesDoc;
  unitIndex: number;
  round: number;
  theme: Theme;
  width: number;
  height: number;
  format: (v: number) => string;
  /** Pinned places drawn behind, each in its own dash pattern (F-04). */
  others?: { unitIndex: number; dash: string }[];
}

/** Dash patterns for pinned places: told apart by pattern and name, never by colour alone. */
export const PIN_DASHES = ["6 3", "1.5 2.5", "8 3 2 3", "3 3"];

function niceStep(span: number): number {
  const raw = span / 4;
  const power = 10 ** Math.floor(Math.log10(raw));
  for (const m of [1, 2, 2.5, 5, 10]) if (raw <= m * power) return m * power;
  return 10 * power;
}

/** One variable in every census: points coloured as on the map, estimates hollow, gaps unbridged. */
export function HistoryChart({
  doc,
  unitIndex,
  round,
  theme,
  width,
  height,
  format,
  others = [],
}: Props) {
  const scale = scales[doc.var];
  const colours = scale?.colours(theme);
  const points = ROUNDS.map((r) => ({ r, obs: observation(doc, r, unitIndex) }));
  const values = points.map((p) => p.obs.value).filter((v): v is number => v !== null);
  if (values.length === 0) return <p className="text-sm text-ink-2">No figures for this place.</p>;
  const series = others.map((o) => ({
    dash: o.dash,
    values: ROUNDS.map((r) => observation(doc, r, o.unitIndex).value),
  }));
  values.push(...series.flatMap((s) => s.values.filter((v): v is number => v !== null)));

  const reference = doc.var.startsWith("growth")
    ? 0
    : doc.var.startsWith("sex_ratio")
      ? 1000
      : null;
  let lo = Math.min(...values, reference ?? Infinity, doc.var.startsWith("growth") ? 0 : 0);
  let hi = Math.max(...values, reference ?? -Infinity);
  if (doc.var.startsWith("sex_ratio")) lo = Math.min(...values, 1000);
  const step = niceStep(hi - lo || Math.abs(hi) || 1);
  lo = Math.floor(lo / step) * step;
  hi = Math.ceil(hi / step) * step;
  const left = 46;
  const right = 46;
  const top = 10;
  const bottom = 22;
  const pw = width - left - right;
  const ph = height - top - bottom;
  const x = (i: number) => left + (i * pw) / (ROUNDS.length - 1);
  const y = (v: number) => top + ph - ((v - lo) / (hi - lo || 1)) * ph;

  const segments: string[] = [];
  let current: string[] = [];
  points.forEach((p, i) => {
    if (p.obs.value === null) {
      if (current.length > 1) segments.push(current.join(" "));
      current = [];
    } else {
      current.push(`${x(i)},${y(p.obs.value)}`);
    }
  });
  if (current.length > 1) segments.push(current.join(" "));

  const ticks: number[] = [];
  for (let t = lo; t <= hi + step / 2; t += step) ticks.push(t);
  // The year shown, as a position between the census ticks (it may fall between censuses).
  const now = (round - ROUNDS[0]) / (ROUNDS[1] - ROUNDS[0]);
  const census = ROUNDS.includes(round);
  const last = observation(doc, round, unitIndex).value;

  return (
    <svg
      width={width}
      height={height}
      className="block overflow-visible"
      role="img"
      aria-label={`${values.length} census figures from ${ROUNDS[0]} to ${ROUNDS[ROUNDS.length - 1]}`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <line
            x1={left}
            x2={left + pw}
            y1={y(t)}
            y2={y(t)}
            className={t === reference ? "stroke-ink-3" : "stroke-line"}
          />
          <text x={left - 6} y={y(t) + 4} textAnchor="end" className="fill-ink-3 text-xs">
            {formatNumber(t, 0)}
          </text>
        </g>
      ))}
      {ROUNDS.map((r, i) =>
        i % 3 === 0 || i === ROUNDS.length - 1 ? (
          <text key={r} x={x(i)} y={height - 6} textAnchor="middle" className="fill-ink-3 text-xs">
            {r}
          </text>
        ) : null,
      )}
      <line
        x1={x(now)}
        x2={x(now)}
        y1={top}
        y2={top + ph}
        className="stroke-ink-3"
        strokeDasharray="2 2"
      />
      {series.map((s, j) => {
        // Each pinned place as plain dashed lines, broken at its gaps, behind this place's line.
        const parts: string[][] = [[]];
        s.values.forEach((v, i) => {
          if (v === null) parts.push([]);
          else parts[parts.length - 1].push(`${x(i)},${y(v)}`);
        });
        return parts
          .filter((part) => part.length > 1)
          .map((part, k) => (
            <polyline
              key={`${j}-${k}`}
              points={part.join(" ")}
              fill="none"
              className="stroke-ink-3"
              strokeWidth={1.5}
              strokeDasharray={s.dash}
            />
          ));
      })}
      {segments.map((s, i) => (
        <polyline
          key={i}
          points={s}
          fill="none"
          className="stroke-ink-2"
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      ))}
      {points.map((p, i) => {
        if (p.obs.value === null) return null;
        const estimated = p.obs.valueClass === "source-estimated";
        const fill =
          scale && colours && onScale(doc.var, p.obs)
            ? colours[classify(p.obs.value, scale.breaks)]
            : undefined;
        return (
          <circle
            key={p.r}
            cx={x(i)}
            cy={y(p.obs.value)}
            r={i === now ? 5 : 3.5}
            className={estimated || !fill ? "fill-surface stroke-ink" : "stroke-ink"}
            fill={estimated ? undefined : fill}
            strokeWidth={estimated ? 1.5 : 1}
          />
        );
      })}
      {!census && last !== null && (
        // A year between censuses: the interpolated value, hollow and dashed (not a census).
        <circle
          cx={x(now)}
          cy={y(last)}
          r={5}
          className="fill-surface stroke-ink"
          strokeWidth={1.5}
          strokeDasharray="2 1.5"
        />
      )}
      {last !== null && last !== undefined && (
        // Beside the last census (the chart keeps a margin for it); above any other point, so
        // it never sits on the later ones, or below when the point is at the top.
        <text
          x={now === ROUNDS.length - 1 ? x(now) + 9 : x(now)}
          y={
            now === ROUNDS.length - 1
              ? y(last) + 4
              : y(last) - 10 >= 4
                ? y(last) - 10
                : y(last) + 18
          }
          textAnchor={now === ROUNDS.length - 1 ? "start" : "middle"}
          className="fill-ink stroke-surface text-xs font-semibold"
          strokeWidth={3}
          paintOrder="stroke"
        >
          {format(last)}
        </text>
      )}
    </svg>
  );
}
