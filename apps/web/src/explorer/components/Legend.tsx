"use client";

import { useState } from "react";
import { circleRadiusPx, scales } from "@/design/scales";
import type { Theme } from "@/design/palette";
import {
  BORDER_LINE,
  BORDER_SOURCES,
  legendClassLine,
  VAR_LEGEND_UNIT,
  VAR_TITLE,
  type GrowthMeasure,
} from "../copy";
import { formatNumber } from "../format";
import type { PaintFacts } from "../paint";
import { Icon } from "./icons";

interface Props {
  varId: string;
  round: number;
  theme: Theme;
  facts: PaintFacts;
  offRound: string | null;
  /** The year shown is between censuses: its values are interpolated. */
  between?: boolean;
  /** Comparing two censuses (F-03): as a change map, or side by side. */
  compare?: { mode: "change" | "swipe"; from: number } | null;
  borders: "official" | "control";
  onBorders: (borders: "official" | "control") => void;
  growth: GrowthMeasure | null;
  onGrowth: (m: GrowthMeasure) => void;
  onInfo: () => void;
  circleMaxPx: number;
  compact?: boolean;
}

function tickLabel(value: number): string {
  return formatNumber(value, 0);
}

function Ramp({
  varId,
  theme,
  counts,
  width,
  histogram,
}: {
  varId: string;
  theme: Theme;
  counts: number[];
  width: number;
  histogram: boolean;
}) {
  const scale = scales[varId];
  if (!scale) return null;
  const colours = scale.colours(theme);
  const gap = 2;
  const sw = (width - gap * (colours.length - 1)) / colours.length;
  const histH = histogram ? 22 : 0;
  const top = histogram ? histH + 4 : 0;
  const max = Math.max(1, ...counts);
  return (
    <svg width={width} height={top + 32} className="block overflow-visible" aria-hidden="true">
      {histogram &&
        counts.map((c, i) => {
          const h = c === 0 ? 0 : Math.max(1.5, (histH * c) / max);
          return (
            <rect
              key={`h${i}`}
              x={i * (sw + gap) + 3}
              y={histH - h}
              width={sw - 6}
              height={h}
              rx={1}
              className="fill-ink-3"
              fillOpacity={0.45}
            />
          );
        })}
      {colours.map((c, i) => (
        <rect key={`s${i}`} x={i * (sw + gap)} y={top} width={sw} height={12} rx={2} fill={c} />
      ))}
      {scale.breaks.map((b, i) => {
        const x = (i + 1) * (sw + gap) - gap / 2;
        const mid = scale.midpoint === b;
        return (
          <g key={`t${i}`}>
            {mid && (
              <line
                x1={x}
                x2={x}
                y1={top - 3}
                y2={top + 15}
                className="stroke-ink"
                strokeWidth={1.5}
              />
            )}
            <text
              x={x}
              y={top + 28}
              textAnchor="middle"
              className={mid ? "fill-ink text-xs font-semibold" : "fill-ink-2 text-xs"}
            >
              {tickLabel(b)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function CirclesKey({ maxPx }: { maxPx: number }) {
  const base = 2 * maxPx + 2;
  const items: [number, string][] = [
    [10_000_000, "1 crore"],
    [5_000_000, "50 lakh"],
    [1_000_000, "10 lakh"],
  ];
  return (
    <svg width={290} height={base + 36} className="block" aria-hidden="true">
      {items.map(([persons, label], i) => {
        const r = circleRadiusPx(persons, maxPx);
        const cx = 44 + i * 96;
        return (
          <g key={label}>
            <circle cx={cx} cy={base - r} r={r} fill="none" className="stroke-ink-2" />
            <text x={cx} y={base + 16} textAnchor="middle" className="fill-ink-2 text-xs">
              {label}
            </text>
            <text x={cx} y={base + 31} textAnchor="middle" className="fill-ink-3 text-xs">
              {formatNumber(persons, 0)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Swatch({ kind }: { kind: "hatch" | "dots" | "limit" }) {
  if (kind === "limit") {
    return (
      <svg width={20} height={14} aria-hidden="true">
        <line
          x1={1}
          x2={19}
          y1={7}
          y2={7}
          className="stroke-ink-2"
          strokeWidth={1.1}
          strokeDasharray="4 3"
        />
      </svg>
    );
  }
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-3.5 w-5 shrink-0 rounded-[2px] ${kind === "hatch" ? "legend-hatch" : "legend-dots"}`}
    />
  );
}

export function noFigureLabel(facts: PaintFacts): string {
  if (facts.offScale) return "No comparable figure, or not enumerated";
  if (facts.noFigure) return "No census figure, or not enumerated";
  return "Not enumerated by the census";
}

export function Legend(props: Props) {
  const { varId, round, facts, compact } = props;
  const [open, setOpen] = useState(false);
  const cmp = props.compare;
  const title = !cmp
    ? `${VAR_TITLE[varId]}, ${round}`
    : cmp.mode === "change"
      ? `${VAR_TITLE[varId]}, ${cmp.from}–${round}`
      : `${VAR_TITLE[varId]}, ${cmp.from} (left) and ${round} (right)`;
  const isSymbols = !scales[varId];
  const full = !compact || open;
  const keys = (
    <ul className="mt-2 grid gap-1.5 text-xs text-ink-2">
      <li className="flex items-center gap-2">
        <Swatch kind="hatch" />
        {noFigureLabel(facts)}
      </li>
      {facts.estimate && (
        <li className="flex items-center gap-2">
          <Swatch kind="dots" />
          Census office estimate (not counted)
        </li>
      )}
      {full && (
        <li className="flex items-center gap-2">
          <Swatch kind="limit" />
          Limit of census enumeration
        </li>
      )}
    </ul>
  );
  const growthSwitch = props.growth && (
    <div
      role="radiogroup"
      aria-label="Growth measure"
      className="mt-2 inline-flex rounded-lg border border-line bg-sunken p-0.5"
    >
      {(["interval", "annual"] as const).map((m) => (
        <button
          key={m}
          type="button"
          role="radio"
          aria-checked={props.growth === m}
          onClick={() => props.onGrowth(m)}
          className={`rounded-md px-2 text-xs ${compact ? "h-9" : "h-7"} ${props.growth === m ? "bg-surface text-ink shadow-[0_0_0_1px_var(--line-strong)]" : "text-ink-2"}`}
        >
          {m === "interval" ? "Per census interval" : "Per year"}
        </button>
      ))}
    </div>
  );
  const direction = varId.startsWith("growth") ? (
    <div className="flex justify-between text-xs text-ink-3">
      <span>← decline</span>
      <span>growth →</span>
    </div>
  ) : varId.startsWith("sex_ratio") ? (
    <div className="flex justify-between text-xs text-ink-3">
      <span>← fewer females</span>
      <span>more females →</span>
    </div>
  ) : null;
  const footer = (
    <>
      {props.offRound && <p className="mt-2 text-xs text-ink-2">{props.offRound}</p>}
      <p className="mt-2.5 border-t border-line pt-2 text-xs text-ink-3">
        {!cmp
          ? legendClassLine(round, props.between)
          : cmp.mode === "change"
            ? `Worked out by this site from the ${cmp.from} and ${round} census figures on 2011 districts`
            : `Left: ${legendClassLine(cmp.from)}. Right: ${legendClassLine(round)}`}
        <br />
        2011 district boundaries, approximate · DataMeet, CC BY 2.5 IN
      </p>
      <div
        role="radiogroup"
        aria-label="How borders are drawn"
        className="mt-2 inline-flex rounded-lg border border-line bg-sunken p-0.5"
      >
        {(["official", "control"] as const).map((b) => (
          <button
            key={b}
            type="button"
            role="radio"
            aria-checked={props.borders === b}
            onClick={() => props.onBorders(b)}
            className={`rounded-md px-2 text-xs ${compact ? "h-9" : "h-7"} ${props.borders === b ? "bg-surface text-ink shadow-[0_0_0_1px_var(--line-strong)]" : "text-ink-2"}`}
          >
            {b === "official" ? "India's official view" : "Lines of control"}
          </button>
        ))}
      </div>
      <p className="mt-1.5 text-xs text-ink-3">
        {BORDER_LINE[props.borders]} {BORDER_SOURCES}
      </p>
    </>
  );
  if (compact) {
    // A strip over the map's foot; "Key" opens the whole legend in place.
    return (
      <section
        aria-label="Legend"
        className="pointer-events-auto max-h-[60vh] overflow-y-auto rounded-xl border border-line bg-surface px-3 pb-2 pt-2.5 shadow-[var(--shadow-float)]"
      >
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-xs font-semibold">{title}</h2>
          <div className="-mr-1 flex items-center">
            <button
              type="button"
              onClick={() => setOpen(!open)}
              aria-expanded={open}
              className="h-9 rounded-lg px-2 text-xs font-medium text-ink-2"
            >
              {open ? "Hide key" : "Key"}
            </button>
            <button
              type="button"
              onClick={props.onInfo}
              className="grid h-9 w-9 place-items-center rounded-lg text-ink-2"
              aria-label="About this layer and its sources"
            >
              <Icon name="info" size={16} />
            </button>
          </div>
        </div>
        <p className="text-xs text-ink-2">{VAR_LEGEND_UNIT[varId]}</p>
        {open && growthSwitch}
        {isSymbols ? (
          open && (
            <div className="mt-2">
              <CirclesKey maxPx={props.circleMaxPx} />
            </div>
          )
        ) : (
          <div className="mt-1">
            <Ramp
              varId={varId}
              theme={props.theme}
              counts={facts.counts}
              width={316}
              histogram={open}
            />
            {open && direction}
          </div>
        )}
        {keys}
        {open ? (
          footer
        ) : (
          <p className="mt-1.5 text-xs text-ink-3">
            {props.between
              ? `${round}: interpolated between censuses`
              : round === 2011
                ? "Census 2011 counts"
                : `Census ${round} figures on 2011 districts`}{" "}
            · boundaries approximate
          </p>
        )}
      </section>
    );
  }
  return (
    <section
      aria-label="Legend"
      className="pointer-events-auto w-[336px] rounded-xl border border-line bg-surface px-4 pb-3 pt-3 shadow-[var(--shadow-float)]"
    >
      <div className="-mr-2 -mt-1 flex items-center justify-between">
        <h2 className="text-sm font-semibold">{title}</h2>
        <button
          type="button"
          onClick={props.onInfo}
          className="grid h-8 w-8 place-items-center rounded-lg text-ink-2 hover:bg-sunken"
          aria-label="About this layer and its sources"
        >
          <Icon name="info" size={18} />
        </button>
      </div>
      <p className="text-xs text-ink-2">{VAR_LEGEND_UNIT[varId]}</p>
      {growthSwitch}
      <div className="mt-2.5">
        {isSymbols ? (
          <CirclesKey maxPx={props.circleMaxPx} />
        ) : (
          <Ramp varId={varId} theme={props.theme} counts={facts.counts} width={304} histogram />
        )}
      </div>
      {direction}
      {keys}
      {footer}
    </section>
  );
}
