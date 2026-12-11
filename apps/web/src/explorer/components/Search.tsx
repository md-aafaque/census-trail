"use client";

import { useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Unit } from "../data";
import { Icon } from "./icons";

function fold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

/** Place search (combobox). Matches official names; "/" focuses it. */
export function Search({
  units,
  onPick,
  compact,
}: {
  units: Unit[];
  onPick: (index: number) => void;
  compact?: boolean;
}) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const input = useRef<HTMLInputElement>(null);
  const names = useMemo(() => {
    const states = new Map(units.filter((u) => u.level !== "district").map((u) => [u.id, u.name]));
    return units.map((u, index) => ({
      index,
      label: u.name,
      detail:
        u.level === "district"
          ? (states.get(u.parent ?? "") ?? "")
          : u.level === "state"
            ? "State or union territory"
            : "Country",
      // Other spellings (for example DataMeet's) match too.
      key: [u.name, ...(u.altNames ?? [])].map(fold).join(" | "),
    }));
  }, [units]);
  const matches = useMemo(() => {
    const q = fold(query.trim());
    if (!q) return [];
    const starts = names.filter((n) => n.key.startsWith(q));
    const contains = names.filter((n) => !n.key.startsWith(q) && n.key.includes(q));
    return [...starts, ...contains].slice(0, 8);
  }, [names, query]);

  const pick = (i: number) => {
    const m = matches[i];
    if (!m) return;
    onPick(m.index);
    setQuery("");
    setOpen(false);
    input.current?.blur();
  };

  const onKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(a + 1, matches.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      pick(active);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className={`relative ${compact ? "w-full" : "w-[290px]"}`}>
      <label className="flex h-9 items-center gap-2 rounded-lg border border-line bg-sunken px-2.5 text-sm text-ink-3 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-ink">
        <Icon name="search" size={18} />
        <span className="sr-only">Search a district or state</span>
        <input
          ref={input}
          role="combobox"
          aria-expanded={open && matches.length > 0}
          aria-controls={listId}
          aria-activedescendant={open && matches[active] ? `${listId}-${active}` : undefined}
          aria-autocomplete="list"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setActive(0);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => window.setTimeout(() => setOpen(false), 150)}
          onKeyDown={onKey}
          disabled={units.length === 0}
          placeholder="Search a district or state"
          className="w-full bg-transparent text-ink outline-none placeholder:text-ink-3 disabled:cursor-wait"
        />
      </label>
      {open && matches.length > 0 && (
        <ul
          id={listId}
          role="listbox"
          className="absolute left-0 right-0 top-10 z-40 overflow-hidden rounded-lg border border-line bg-surface py-1 shadow-[var(--shadow-float)]"
        >
          {matches.map((m, i) => (
            <li
              key={m.index}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(i);
              }}
              className={`flex cursor-pointer items-baseline justify-between gap-3 px-3 py-2 text-sm ${i === active ? "bg-sunken" : ""}`}
            >
              <span className="text-ink">{m.label}</span>
              <span className="truncate text-xs text-ink-3">{m.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
