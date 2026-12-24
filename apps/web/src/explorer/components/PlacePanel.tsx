"use client";

import { useState } from "react";
import type { Theme } from "@/design/palette";
import { FLAG_TEXT, kindOfFigure, NO_FIGURE_TEXT, VAR_TITLE, VAR_UNIT } from "../copy";
import { observation, type Unit } from "../data";
import { formatNumber, formatVar } from "../format";
import { onScale, type UnitPaint } from "../paint";
import { provenance, type Bundle } from "../provenance";
import { HistoryChart, PIN_DASHES } from "./HistoryChart";
import { Icon } from "./icons";
import { Provenance } from "./Provenance";

interface Props {
  bundle: Bundle;
  unitIndex: number;
  varId: string;
  round: number;
  /** The year is between censuses: its figures are interpolated. */
  between?: boolean;
  theme: Theme;
  paint: UnitPaint | undefined;
  rank: { rank: number; of: number } | null;
  approximateNote: string;
  mobile: boolean;
  /** 768–1023 px: the panel is narrower. */
  narrow?: boolean;
  /** The variable drawn in the history chart, when it differs from the key figure's (compare). */
  chartVar?: string;
  /** Comparing: the earlier census of the change shown. */
  from?: number;
  onClose: () => void;
  /** Pins (F-04): whether this place is pinned, whether more can be, and the others pinned. */
  pinned: boolean;
  canPin: boolean;
  onPin: () => void;
  pins: { unitIndex: number; name: string }[];
  onOpen: (unitIndex: number) => void;
  onUnpin: (unitIndex: number) => void;
}

function ordinal(n: number): string {
  const tens = n % 100;
  const suffix =
    tens >= 11 && tens <= 13
      ? "th"
      : (({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] ?? "th");
  return `${formatNumber(n, 0)}${suffix}`;
}

function levelLine(unit: Unit, units: Unit[]): string {
  if (unit.level === "country") return "Country";
  if (unit.level === "state") return "State or union territory";
  const state = units.find((u) => u.id === unit.parent);
  return `District · ${state?.name ?? ""}`;
}

export function PlacePanel(props: Props) {
  const { bundle, unitIndex, varId, round, theme } = props;
  const chartVar = props.chartVar ?? varId;
  const unit = bundle.units[unitIndex];
  const [open, setOpen] = useState<string | null>(null);
  const doc = bundle.docs[varId];
  if (!unit || !doc) return null;
  const obs = observation(doc, round, unitIndex);
  const shown = onScale(varId, obs);
  const toggle = (key: string) => setOpen((o) => (o === key ? null : key));

  const rows: { key: string; label: string; varId: string }[] = [
    { key: "persons", label: "Population", varId: "pop.persons" },
    { key: "growth", label: "Change since the previous census", varId: "growth.pct" },
    { key: "sexratio", label: "Sex ratio", varId: "sex_ratio.females_per_1000_males" },
  ];

  const offScaleText =
    obs.status === "value" && !shown && obs.baseYear !== null
      ? `Growth over ${obs.year - obs.baseYear} years (${obs.baseYear}–${obs.year}). The per-census scale compares 10-year changes, so it is not coloured there; switch to "Per year" to compare it.`
      : null;
  const reason = obs.status !== "value" ? NO_FIGURE_TEXT[obs.status] : offScaleText;
  const shapeNote =
    unit.shapeDeviationPct !== undefined &&
    Math.abs(unit.shapeDeviationPct) > 10 &&
    unit.shapeKm2 !== undefined
      ? `The outline drawn here covers about ${formatNumber(unit.shapeKm2, 0)} km², but the census area is ${formatNumber(unit.areaKm2, 0)} km². Density uses the census area.`
      : null;
  const unitNotes = unit.notes.map((id) => bundle.notes[id]).filter(Boolean);

  const position = props.mobile
    ? "fixed inset-x-0 bottom-0 top-[38%] z-30 rounded-t-2xl shadow-[0_-8px_32px_rgb(0_0_0/0.16)]"
    : `absolute bottom-0 right-0 top-0 z-20 border-l border-line ${props.narrow ? "w-[360px]" : "w-[400px]"}`;

  return (
    <aside
      aria-label={unit.name}
      className={`${position} overflow-y-auto overscroll-contain bg-surface px-5 pb-6 pt-3 lg:px-6`}
    >
      {props.mobile && (
        <div aria-hidden="true" className="mx-auto mb-3 h-1 w-9 rounded bg-line-strong" />
      )}
      <div className="flex min-h-9 items-center justify-between">
        <div className="text-xs uppercase tracking-[0.06em] text-ink-3">
          {levelLine(unit, bundle.units)}
        </div>
        <div className="-mr-2 flex">
          <button
            type="button"
            onClick={props.onPin}
            disabled={!props.pinned && !props.canPin}
            aria-pressed={props.pinned}
            aria-label={
              props.pinned
                ? `Unpin ${unit.name}`
                : props.canPin
                  ? `Pin ${unit.name} to compare its chart with other places`
                  : "Four places are pinned: unpin one to pin this place"
            }
            title={props.pinned ? "Unpin" : props.canPin ? "Pin to compare" : "Four places pinned"}
            className={`grid h-11 w-11 place-items-center rounded-lg disabled:opacity-40 ${props.pinned ? "bg-ink text-surface" : "text-ink-2 hover:bg-sunken"}`}
          >
            <Icon name="pin" />
          </button>
          <button
            type="button"
            onClick={props.onClose}
            aria-label={`Close ${unit.name}`}
            className="grid h-11 w-11 place-items-center rounded-lg text-ink-2 hover:bg-sunken"
          >
            <Icon name="close" />
          </button>
        </div>
      </div>
      <h2 className="font-serif text-[26px] font-semibold leading-8 tracking-tight lg:text-3xl lg:leading-9">
        {unit.name}
      </h2>
      <p className="text-xs text-ink-3">
        {unit.level === "district"
          ? `Census 2011 district ${unit.districtCode} · 2011 boundaries`
          : unit.level === "state"
            ? `Census 2011 state code ${unit.stateCode} · 2011 boundaries`
            : "2011 boundaries"}
      </p>

      <section className="mt-4">
        <div className="text-sm text-ink-2">
          {VAR_TITLE[varId]}, {props.from ? `${props.from}–${round}` : round}
        </div>
        <div className="mt-0.5 flex flex-wrap items-baseline gap-x-2">
          <span className="text-3xl font-semibold leading-9 tracking-tight [font-variant-numeric:proportional-nums]">
            {obs.value !== null ? formatVar(varId, obs.value) : "No figure"}
          </span>
          {obs.value !== null && <span className="text-sm text-ink-2">{VAR_UNIT[varId]}</span>}
          {obs.value !== null && (
            <button
              type="button"
              onClick={() => toggle("key")}
              aria-expanded={open === "key"}
              aria-label="Where this number comes from"
              className={`grid h-8 w-8 place-items-center self-center rounded-lg ${open === "key" ? "bg-ink text-surface" : "text-ink-2 hover:bg-sunken"}`}
            >
              <Icon name="info" size={18} />
            </button>
          )}
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          {obs.valueClass && (
            <span
              className={`inline-flex h-6 items-center gap-1.5 rounded-full border border-line-strong pr-2 text-xs text-ink-2 ${props.paint ? "pl-1.5" : "pl-2"}`}
            >
              {/* The swatch matches the place's colour on the map; India and states have none. */}
              {props.paint && (
                <span
                  aria-hidden="true"
                  className="h-3 w-3 rounded-[3px] shadow-[inset_0_0_0_1px_rgb(0_0_0/0.12)]"
                  style={{ background: props.paint.colour }}
                />
              )}
              {kindOfFigure(obs.valueClass, doc.derived)}
            </span>
          )}
          {props.rank && (
            <span className="text-sm text-ink-2">
              {ordinal(props.rank.rank)} highest of {formatNumber(props.rank.of, 0)} districts
            </span>
          )}
        </div>
        {reason && <p className="mt-2 text-sm text-ink-2">{reason}</p>}
        {obs.flags.map((f) => (
          <p key={f} className="mt-1.5 text-sm text-ink-2">
            {FLAG_TEXT[f] ?? f}
          </p>
        ))}
        {open === "key" &&
          (() => {
            const model = provenance(bundle, varId, unitIndex, round);
            return (
              model && (
                <Provenance model={model} unit={VAR_UNIT[varId]} onClose={() => setOpen(null)} />
              )
            );
          })()}
      </section>

      <figure className="mt-5">
        <figcaption className="text-sm font-semibold">
          {VAR_TITLE[chartVar]} in every census
        </figcaption>
        <div className="mt-2">
          <HistoryChart
            doc={bundle.docs[chartVar] ?? doc}
            unitIndex={unitIndex}
            round={round}
            theme={theme}
            width={props.mobile || props.narrow ? 312 : 352}
            height={props.mobile ? 128 : 150}
            format={(v) => formatVar(chartVar, v)}
            others={props.pins.map((p, i) => ({ unitIndex: p.unitIndex, dash: PIN_DASHES[i] }))}
          />
        </div>
        {props.pins.length > 0 && (
          <ul className="mt-2 grid gap-1 text-sm" aria-label="Pinned places">
            {props.pins.map((p, i) => (
              <li key={p.unitIndex} className="flex items-center gap-2">
                <svg width="28" height="8" aria-hidden="true" className="shrink-0">
                  <line
                    x1="0"
                    y1="4"
                    x2="28"
                    y2="4"
                    className="stroke-ink-3"
                    strokeWidth={1.5}
                    strokeDasharray={PIN_DASHES[i]}
                  />
                </svg>
                <button
                  type="button"
                  onClick={() => props.onOpen(p.unitIndex)}
                  className="min-w-0 flex-1 truncate text-left text-ink-2 hover:text-ink hover:underline"
                >
                  {p.name}
                </button>
                <button
                  type="button"
                  onClick={() => props.onUnpin(p.unitIndex)}
                  aria-label={`Unpin ${p.name}`}
                  className="grid h-8 w-8 place-items-center rounded-md text-ink-3 hover:bg-sunken"
                >
                  <Icon name="close" size={14} />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-1.5 text-xs text-ink-3">
          Points are coloured as on the map. Hollow points are census office estimates; gaps are
          census years with no figure.
        </p>
      </figure>

      <section className="mt-5">
        <h3 className="text-sm font-semibold">
          {props.between ? `${round}, between censuses (interpolated)` : `Census ${round}`}
        </h3>
        <dl className="mt-1.5">
          {rows.map((row) => {
            const d = bundle.docs[row.varId];
            const o = d ? observation(d, round, unitIndex) : null;
            const label =
              row.key === "growth" && o?.baseYear ? `Change since ${o.baseYear}` : row.label;
            return (
              <div
                key={row.key}
                className="grid grid-cols-[1fr_auto] items-center gap-x-3 border-b border-line py-1.5 text-sm"
              >
                <dt className="text-ink-2">{label}</dt>
                <dd className="flex items-center gap-1.5 font-medium">
                  {o?.value != null ? formatVar(row.varId, o.value) : d ? "No figure" : "…"}
                  {row.varId.startsWith("sex_ratio") && o?.value != null && (
                    <span className="font-normal text-ink-3">per 1,000 males</span>
                  )}
                  {o?.value != null && (
                    <button
                      type="button"
                      onClick={() => toggle(row.key)}
                      aria-expanded={open === row.key}
                      aria-label={`Where the ${row.label.toLowerCase()} figure comes from`}
                      className={`grid h-7 w-7 place-items-center rounded-md ${open === row.key ? "bg-ink text-surface" : "text-ink-3 hover:bg-sunken"}`}
                    >
                      <Icon name="info" size={16} />
                    </button>
                  )}
                </dd>
                {open === row.key &&
                  (() => {
                    const model = provenance(bundle, row.varId, unitIndex, round);
                    return (
                      model && (
                        <dd className="col-span-2">
                          <Provenance
                            model={model}
                            unit={VAR_UNIT[row.varId]}
                            onClose={() => setOpen(null)}
                          />
                        </dd>
                      )
                    );
                  })()}
              </div>
            );
          })}
          <div className="flex items-center justify-between gap-3 border-b border-line py-1.5 text-sm">
            <dt className="text-ink-2">Area (census)</dt>
            <dd className="font-medium">
              {formatNumber(unit.areaKm2, unit.areaKm2 < 100 ? 2 : 0)} km²
            </dd>
          </div>
        </dl>
      </section>

      {(shapeNote || unitNotes.length > 0) && (
        <section className="mt-5">
          <h3 className="text-sm font-semibold">Notes</h3>
          {shapeNote && (
            <div className="mt-2 flex gap-2.5 rounded-lg bg-sunken px-3 py-2.5">
              <Icon name="note" size={18} className="mt-0.5 shrink-0 text-ink-3" />
              <div>
                <div className="text-sm font-semibold">Map shape</div>
                <p className="text-sm text-ink-2">{shapeNote}</p>
              </div>
            </div>
          )}
          {unitNotes.map((n) => (
            <details key={n.text} className="mt-2 rounded-lg bg-sunken px-3 py-2.5 text-sm">
              <summary className="cursor-pointer text-ink-2">{n.summary}</summary>
              <p className="mt-1 text-xs text-ink-3">Census note, verbatim: “{n.text}”</p>
            </details>
          ))}
        </section>
      )}

      <section className="mt-5 text-xs text-ink-2">
        <h3 className="text-sm font-semibold text-ink">Sources</h3>
        <p className="mt-1">
          Census of India 2011: Table A-2 (population 1901–2011) and Table A-1 (areas). District
          boundaries: DataMeet India community, CC BY 2.5 IN.
        </p>
        <p className="mt-1 text-ink-3">{props.approximateNote}</p>
      </section>
    </aside>
  );
}
