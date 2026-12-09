"use client";

import { useMemo, useState, type MouseEvent } from "react";
import { kindOfFigure, NO_FIGURE_SHORT, VAR_LEGEND_UNIT, VAR_TITLE } from "../copy";
import { observation, type Unit, type ValuesDoc } from "../data";
import { formatVar } from "../format";
import { onScale, type UnitPaint } from "../paint";

interface Props {
  doc: ValuesDoc;
  units: Unit[];
  round: number;
  paints: Map<number, UnitPaint>;
  onSelect: (index: number) => void;
}

function fold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

/**
 * The table twin of the map: the same variable, year and figures, for every district. Ranks
 * count only the figures on the map's scale, as the place panel does: growth over an interval far
 * from ten years has no rank, and says how long its interval is.
 */
export function TableView({ doc, units, round, paints, onSelect }: Props) {
  const [filter, setFilter] = useState("");
  const [descending, setDescending] = useState(true);
  const rows = useMemo(() => {
    const states = new Map(units.filter((u) => u.level === "state").map((u) => [u.id, u.name]));
    const list = units
      .map((u, index) => ({ u, index, obs: observation(doc, round, index) }))
      .filter((r) => r.u.level === "district")
      .map((r) => ({
        ...r,
        state: states.get(r.u.parent ?? "") ?? "",
        ranked: onScale(doc.var, r.obs),
        notes: new Set([...r.obs.notes, ...r.u.notes]).size,
        rank: null as number | null,
      }));
    const ranked = list
      .filter((r) => r.ranked)
      .sort((a, b) => (b.obs.value as number) - (a.obs.value as number));
    ranked.forEach((r, i) => (r.rank = i + 1));
    return list;
  }, [doc, units, round]);
  const shown = useMemo(() => {
    const q = fold(filter.trim());
    const list = q ? rows.filter((r) => fold(`${r.u.name} ${r.state}`).includes(q)) : rows;
    return [...list].sort((a, b) => {
      const av = a.obs.value;
      const bv = b.obs.value;
      if (av === null) return bv === null ? 0 : 1;
      if (bv === null) return -1;
      return descending ? bv - av : av - bv;
    });
  }, [rows, filter, descending]);
  const open = (index: number) => (e: MouseEvent) => {
    e.stopPropagation();
    onSelect(index);
  };
  const cell = "border-b border-line px-3 py-2";
  const head = "border-b border-line-strong px-3 py-2.5 font-semibold";

  return (
    <section
      aria-label="Table view"
      className="absolute inset-0 z-10 overflow-auto bg-paper px-4 py-5 lg:px-8 lg:py-6"
    >
      <div className="mx-auto max-w-[1000px]">
        <div className="text-xs uppercase tracking-[0.06em] text-ink-3">
          Table view · same data as the map
        </div>
        <h2 className="font-serif text-2xl font-semibold">
          {VAR_TITLE[doc.var]}, {round}: {rows.length} districts
        </h2>
        <p className="text-sm text-ink-2">
          {VAR_LEGEND_UNIT[doc.var]}. Select a row to open the place.
        </p>
        <label className="mt-3 flex h-10 max-w-sm items-center gap-2 rounded-lg border border-line-strong bg-surface px-3 text-sm">
          <span className="sr-only">Filter districts or states</span>
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter districts or states"
            className="w-full bg-transparent outline-none placeholder:text-ink-3"
          />
        </label>
        <table className="mt-3 w-full border-collapse overflow-hidden rounded-xl border border-line bg-surface text-sm">
          <thead>
            <tr className="bg-sunken text-left text-xs text-ink-2">
              <th scope="col" className={`${head} w-14 text-right`}>
                Rank
              </th>
              <th scope="col" className={head}>
                District
              </th>
              <th scope="col" className={`${head} hidden sm:table-cell`}>
                State
              </th>
              <th
                scope="col"
                aria-sort={descending ? "descending" : "ascending"}
                className={`${head} text-right`}
              >
                <button
                  type="button"
                  onClick={() => setDescending((d) => !d)}
                  className="underline-offset-2 hover:underline"
                >
                  {VAR_TITLE[doc.var]} {descending ? "↓" : "↑"}
                </button>
              </th>
              <th scope="col" className={`${head} hidden md:table-cell`}>
                Kind of figure
              </th>
              <th scope="col" className={`${head} hidden text-right md:table-cell`}>
                Notes
              </th>
            </tr>
          </thead>
          <tbody>
            {shown.map(({ u, index, obs, state, rank, notes }) => (
              <tr key={u.id} className="cursor-pointer hover:bg-sunken" onClick={open(index)}>
                <td className={`${cell} text-right text-ink-2`}>{rank ?? "–"}</td>
                <td className={`${cell} font-medium`}>
                  <button type="button" onClick={open(index)} className="text-left hover:underline">
                    {u.name}
                  </button>
                </td>
                <td className={`${cell} hidden text-ink-2 sm:table-cell`}>{state}</td>
                <td className={`${cell} text-right`}>
                  {obs.value === null ? (
                    <span className="text-ink-2">{NO_FIGURE_SHORT[obs.status]}</span>
                  ) : (
                    <>
                      {formatVar(doc.var, obs.value)}
                      {rank === null && obs.baseYear !== null && (
                        <span className="block text-xs text-ink-3">
                          over {obs.year - obs.baseYear} years ({obs.baseYear}–{obs.year})
                        </span>
                      )}
                    </>
                  )}
                </td>
                <td className={`${cell} hidden text-ink-2 md:table-cell`}>
                  <span
                    aria-hidden="true"
                    className="mr-2 inline-block h-3 w-3 rounded-[3px] align-[-1px] shadow-[inset_0_0_0_1px_rgb(0_0_0/0.12)]"
                    style={{ background: paints.get(index)?.colour }}
                  />
                  {obs.valueClass ? kindOfFigure(obs.valueClass, doc.derived) : "No figure"}
                </td>
                <td className={`${cell} hidden text-right text-ink-2 md:table-cell`}>
                  {notes || "–"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
