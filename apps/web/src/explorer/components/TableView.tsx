"use client";

import { useMemo, useState } from "react";
import { kindOfFigure, VAR_LEGEND_UNIT, VAR_TITLE } from "../copy";
import { observation, type Unit, type ValuesDoc } from "../data";
import { formatVar } from "../format";
import type { UnitPaint } from "../paint";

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

/** The table twin of the map: the same variable, year and figures, for every district. */
export function TableView({ doc, units, round, paints, onSelect }: Props) {
  const [filter, setFilter] = useState("");
  const [descending, setDescending] = useState(true);
  const rows = useMemo(() => {
    const states = new Map(units.filter((u) => u.level === "state").map((u) => [u.id, u.name]));
    return units
      .map((u, index) => ({ u, index, obs: observation(doc, round, index) }))
      .filter((r) => r.u.level === "district")
      .map((r) => ({ ...r, state: states.get(r.u.parent ?? "") ?? "" }));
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
              <th scope="col" className="border-b border-line-strong px-3 py-2.5 font-semibold">
                District
              </th>
              <th
                scope="col"
                className="hidden border-b border-line-strong px-3 py-2.5 font-semibold sm:table-cell"
              >
                State
              </th>
              <th
                scope="col"
                aria-sort={descending ? "descending" : "ascending"}
                className="border-b border-line-strong px-3 py-2.5 text-right font-semibold"
              >
                <button
                  type="button"
                  onClick={() => setDescending((d) => !d)}
                  className="underline-offset-2 hover:underline"
                >
                  {VAR_TITLE[doc.var]} {descending ? "↓" : "↑"}
                </button>
              </th>
              <th
                scope="col"
                className="hidden border-b border-line-strong px-3 py-2.5 font-semibold md:table-cell"
              >
                Kind of figure
              </th>
            </tr>
          </thead>
          <tbody>
            {shown.map(({ u, index, obs, state }) => (
              <tr
                key={u.id}
                className="cursor-pointer hover:bg-sunken"
                onClick={() => onSelect(index)}
              >
                <td className="border-b border-line px-3 py-2 font-medium">
                  <button
                    type="button"
                    onClick={() => onSelect(index)}
                    className="text-left hover:underline"
                  >
                    {u.name}
                  </button>
                </td>
                <td className="hidden border-b border-line px-3 py-2 text-ink-2 sm:table-cell">
                  {state}
                </td>
                <td className="border-b border-line px-3 py-2 text-right">
                  {obs.value !== null ? formatVar(doc.var, obs.value) : "No figure"}
                </td>
                <td className="hidden border-b border-line px-3 py-2 text-ink-2 md:table-cell">
                  <span
                    aria-hidden="true"
                    className="mr-2 inline-block h-3 w-3 rounded-[3px] align-[-1px] shadow-[inset_0_0_0_1px_rgb(0_0_0/0.12)]"
                    style={{ background: paints.get(index)?.colour }}
                  />
                  {obs.valueClass ? kindOfFigure(obs.valueClass, doc.derived) : "No figure"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
